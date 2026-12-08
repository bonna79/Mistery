#!/usr/bin/env python3
"""Manual search / edit / dependency tracing inside the files Mistery writes.

Two kinds of file:

* NAME.v (rebuildable site-level source, with NAME.sidecar.json next to it) -> SiteNetlist
    - search instance names, block types, parameter names, parameter values, wire names
    - change a parameter value, delete a parameter (the setting goes back to the bitstream default),
      clear every parameter of a block
    - relations: who drives a block (parents), who it drives (children), the whole chain up/down
      level by level with counts, and "is A a child of B" with the path
    - save() writes the file in exactly the format convert.py emits, keeps a .bak copy and checks that
      the result still rebuilds (sitev.parse against the sidecar). Wires and port connections can not be
      edited or deleted: that would need re-routing, which the rebuild refuses.
  LAB / MLAB blocks are traced per ALM: port X_bN and parameter NAME__N belong to ALM N ("INST#bN").
  Ports without _bN on a LAB (clocks, enables, clears) are shared by all its ALMs.

* any other text file (NAME_rtl.v, NAME_sim.v, ...) -> TextFile
    - search lines, change a line, delete a line, replace in all hits
    - relations from `assign X = ...;` and `X <= ...;` statements (X depends on every identifier
      on the right hand side). Edits here do not go into REBUILD RBF (that reads NAME.v only).

Command line:
  python search.py FILE QUERY [--regex] [--case] [--up N] [--down N]
"""
import json, re, shutil, sys
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "netlist"))
import sitev  # noqa: E402

ALM_TYPES = ("LAB", "MLAB")
ALM_PORT = re.compile(r"_b(\d+)$")
ALM_PARAM = re.compile(r"__(\d)$")
SHARED = "#shared"


class Hit:
    __slots__ = ("kind", "inst", "key", "value", "line")

    def __init__(self, kind, inst, key="", value="", line=None):
        self.kind, self.inst, self.key, self.value, self.line = kind, inst, key, value, line

    def __repr__(self):
        return f"Hit({self.kind}, {self.inst}, {self.key}, {self.value})"


def matcher(query, regex=False, case=False, whole=False):
    """query -> function(str) -> bool."""
    if not regex:
        query = re.escape(query)
    if whole:
        query = rf"(?<![A-Za-z0-9_]){query}(?![A-Za-z0-9_])"
    rx = re.compile(query, 0 if case else re.IGNORECASE)
    return lambda s: bool(rx.search(s)), rx


# ============================================================================ site-level netlist (NAME.v)


class Inst:
    __slots__ = ("name", "type", "params", "ports")

    def __init__(self, name, typ):
        self.name, self.type = name, typ
        self.params = {}      # param -> value (ordered as in the file)
        self.ports = []       # [(port, wire)] as in the file, PAD_ ports included


class SiteNetlist:
    kind = "site"

    def __init__(self, path):
        self.path = Path(path)
        self.sidecar_path = Path(str(self.path.with_suffix("")) + ".sidecar.json")
        self.dirty = False
        self._load(self.path.read_text())

    # ------------------------------------------------------------------ parsing (format of sitev.emit)
    def _load(self, text):
        self.head, self.wires, self.insts, self.tail = [], [], {}, []
        cur, state = None, None
        for line in text.splitlines():
            s = line.strip()
            if state is None:
                if s.startswith("wire ") and s.endswith(";"):
                    self.wires.append(s[5:-1].strip())
                elif s.startswith("mistral_"):
                    typ = s.split()[0][len("mistral_"):]
                    if s.endswith("#("):
                        cur, state = Inst(None, typ), "params"
                    else:
                        cur = Inst(s.split()[1], typ)
                        self.insts[cur.name] = cur
                        state = None if s.endswith(");") else "ports"
                elif s == "endmodule":
                    self.tail.append(line)
                elif not self.wires and not self.insts:
                    self.head.append(line)
                elif s:
                    raise ValueError(f"unexpected line in site netlist: {line!r}")
            elif state == "params":
                if s == ")":
                    state = "name"
                    continue
                m = re.fullmatch(r'\.(\w+)\("([^"]*)"\),?', s)
                if not m:
                    raise ValueError(f"bad parameter line: {line!r}")
                cur.params[m.group(1)] = m.group(2)
            elif state == "name":
                cur.name = s.split()[0]
                self.insts[cur.name] = cur
                state = None if s.endswith(");") else "ports"
            elif state == "ports":
                if s == ");":
                    state = None
                    continue
                m = re.fullmatch(r"\.(\w+)\((\w+)\),?", s)
                if not m:
                    raise ValueError(f"bad port line: {line!r}")
                cur.ports.append((m.group(1), m.group(2)))
        if not self.insts:
            raise ValueError("no mistral_ instances: not a Mistery NAME.v file")
        self._graph()

    def _elem(self, inst, port):
        if inst.type in ALM_TYPES:
            m = ALM_PORT.search(port)
            return f"{inst.name}#b{m.group(1)}" if m else inst.name + SHARED
        return inst.name

    def _graph(self):
        """wire -> driver / sinks, element -> in/out wires."""
        self.driver, self.sinks = {}, {}
        self.w_in, self.w_out = {}, {}          # element -> set(wires)
        for inst in self.insts.values():
            site = sitev._site(inst.name)
            for port, w in inst.ports:
                if port.startswith("PAD_"):
                    continue
                e = self._elem(inst, port)
                if sitev.wire_name(sitev.port_join(site, port)) == w:
                    self.driver[w] = (inst.name, port, e)
                    self.w_out.setdefault(e, set()).add(w)
                else:
                    self.sinks.setdefault(w, []).append((inst.name, port, e))
                    self.w_in.setdefault(e, set()).add(w)

    # ------------------------------------------------------------------ search
    def search(self, query, regex=False, case=False, whole=False,
               fields=("inst", "type", "param", "value", "wire"), limit=20000):
        ok, _ = matcher(query, regex, case, whole)
        hits = []
        for inst in self.insts.values():
            if "inst" in fields and ok(inst.name):
                hits.append(Hit("inst", inst.name))
            elif "type" in fields and ok(inst.type):
                hits.append(Hit("type", inst.name, inst.type))
            for k, v in inst.params.items():
                if ("param" in fields and ok(k)) or ("value" in fields and ok(v)):
                    hits.append(Hit("param", inst.name, k, v))
            if len(hits) >= limit:
                return hits
        if "wire" in fields:
            for w in self.wires:
                if ok(w):
                    d = self.driver.get(w)
                    hits.append(Hit("wire", d[0] if d else "", w, f"{len(self.sinks.get(w, []))} sinks"))
                    if len(hits) >= limit:
                        break
        return hits

    def count(self, query, **kw):
        return len(self.search(query, **kw))

    # ------------------------------------------------------------------ editing
    def set_param(self, inst, key, value):
        value = str(value)
        if '"' in value or "\n" in value:
            raise ValueError("a parameter value can not contain quotes or new lines")
        self.insts[inst].params[key] = value
        self.dirty = True

    def delete_param(self, inst, key):
        del self.insts[inst].params[key]
        self.dirty = True

    def clear_inst(self, inst):
        """Delete every parameter of a block (it keeps its connections, all settings go to default)."""
        n = len(self.insts[inst].params)
        self.insts[inst].params.clear()
        self.dirty = True
        return n

    def replace_in_values(self, hits, query, repl, regex=False, case=False):
        """Replace query by repl in the value of every parameter hit. Returns the number changed."""
        _, rx = matcher(query, regex, case)
        n = 0
        for h in hits:
            if h.kind == "param" and h.key in self.insts[h.inst].params:
                old = self.insts[h.inst].params[h.key]
                new = rx.sub(repl if regex else repl.replace("\\", "\\\\"), old)
                if new != old:
                    self.set_param(h.inst, h.key, new)
                    n += 1
        return n

    def delete_hits(self, hits):
        n = 0
        for h in hits:
            if h.kind == "param" and h.key in self.insts[h.inst].params:
                self.delete_param(h.inst, h.key)
                n += 1
        return n

    # ------------------------------------------------------------------ writing
    def text(self):
        v = list(self.head) + [f"  wire {w};" for w in self.wires]
        for inst in self.insts.values():
            lines = [f"  mistral_{inst.type}"]
            if inst.params:
                lines[0] += " #("
                lines += [f"    .{k}(\"{val}\")," for k, val in inst.params.items()]
                lines[-1] = lines[-1].rstrip(",")
                lines.append("  )")
            ports = [f"    .{p}({w})" for p, w in inst.ports]
            head = f"{inst.name} (" + ("" if ports else ");")
            if inst.params:
                lines.append(f"  {head}")
            else:
                lines[0] += f" {head}"
            if ports:
                lines += [p + "," for p in ports[:-1]] + [ports[-1], "  );"]
            v += lines
        v += self.tail
        return "\n".join(v) + "\n"

    def check(self, text=None):
        """Raise if the text would not rebuild (needs the sidecar). Returns False if there is no sidecar."""
        if not self.sidecar_path.is_file():
            return False
        sitev.parse(text or self.text(), json.loads(self.sidecar_path.read_text()))
        return True

    def save(self, path=None, backup=True, validate=True):
        path = Path(path) if path else self.path
        text = self.text()
        checked = self.check(text) if validate else False
        if backup and path.exists():
            shutil.copyfile(path, str(path) + ".bak")
        path.write_text(text, newline="\n")
        if path != self.path:
            side = Path(str(path.with_suffix("")) + ".sidecar.json")
            if self.sidecar_path.is_file() and not side.exists():
                shutil.copyfile(self.sidecar_path, side)   # REBUILD RBF needs it next to the source
        self.dirty = False
        return checked

    # ------------------------------------------------------------------ relations
    def element_of(self, hit_or_name):
        """Hit / instance name / wire name / 'INST#bN' -> element id."""
        if isinstance(hit_or_name, Hit):
            h = hit_or_name
            if h.kind == "wire":
                d = self.driver.get(h.key)
                return d[2] if d else None
            inst = self.insts[h.inst]
            if h.kind == "param" and inst.type in ALM_TYPES:
                m = ALM_PARAM.search(h.key)
                if m:
                    return f"{inst.name}#b{m.group(1)}"
            return inst.name
        n = hit_or_name
        if n in self.insts or "#" in n:
            return n
        d = self.driver.get(n)
        return d[2] if d else None

    def _parts(self, e):
        """Element -> the graph elements it covers (a whole LAB covers its ALMs and its shared ports)."""
        if "#" in e:
            return [e]
        inst = self.insts.get(e)
        if inst and inst.type in ALM_TYPES:
            return [k for k in set(self.w_in) | set(self.w_out) if k.split("#")[0] == e]
        return [e]

    def in_wires(self, e, shared=True):
        ws = set()
        for p in self._parts(e):
            ws |= self.w_in.get(p, set())
        if shared and "#b" in e:
            ws |= self.w_in.get(e.split("#")[0] + SHARED, set())
        return ws

    def out_wires(self, e):
        ws = set()
        for p in self._parts(e):
            ws |= self.w_out.get(p, set())
        return ws

    def parents(self, e, shared=True):
        """[(parent element, wire, my port)] : who drives e."""
        out = []
        for w in sorted(self.in_wires(e, shared)):
            d = self.driver.get(w)
            port = next((p for i, p, x in self.sinks.get(w, []) if x.split("#")[0] == e.split("#")[0]), "")
            out.append((d[2] if d else "(pin / routing)", w, port))
        return out

    def children(self, e):
        """[(child element, wire, child port)] : who e drives."""
        out = []
        for w in sorted(self.out_wires(e)):
            for inst, port, x in self.sinks.get(w, []):
                out.append((x, w, port))
        return out

    def chain(self, e, direction="up", depth=3, shared=False, max_nodes=50000):
        """Levels of the dependency chain: [[elements at distance 1], [distance 2], ...].
        shared=False does not follow LAB clock / enable / clear inputs past the first level (they reach
        almost everything)."""
        seen, levels, frontier = {e}, [], [e]
        for d in range(depth):
            nxt = []
            for x in frontier:
                rel = self.parents(x, shared or d == 0) if direction == "up" else self.children(x)
                for y, _, _ in rel:
                    if y.startswith("("):
                        continue
                    if y not in seen:
                        seen.add(y)
                        nxt.append(y)
            if not nxt:
                break
            levels.append(sorted(nxt))
            if len(seen) > max_nodes:
                break
            frontier = [y for y in nxt if shared or not y.endswith(SHARED)]
        return levels

    def find_path(self, child, parent, depth=12, shared=False):
        """Shortest driver path parent -> ... -> child, or None. 'child is a child of parent'."""
        start = self.element_of(child)
        goal = self.element_of(parent)
        if not start or not goal:
            return None
        goal_inst = goal.split("#")[0]
        prev, q = {start: None}, deque([(start, 0)])
        while q:
            x, d = q.popleft()
            if x != start and (x == goal or ("#" not in goal and x.split("#")[0] == goal_inst)):
                out = [x]
                while prev[out[-1]] is not None:
                    out.append(prev[out[-1]][0])
                return [(n, prev[n][1] if prev[n] else None) for n in out]   # parent first
            if d >= depth:
                continue
            for y, w, _ in self.parents(x, shared or d == 0):
                if not y.startswith("(") and y not in prev:
                    prev[y] = (x, w)
                    q.append((y, d + 1))
        return None

    def describe(self, e):
        inst = self.insts.get(e.split("#")[0])
        alm = ALM_PORT.search(e.replace("#", "_")) if "#b" in e else None
        params = {}
        if inst:
            params = {k: v for k, v in inst.params.items()
                      if not alm or ALM_PARAM.search(k) is None or ALM_PARAM.search(k).group(1) == alm.group(1)}
        return {"element": e, "type": inst.type if inst else "?", "params": params}


# ============================================================================ any text file (_rtl.v, _sim.v, ...)

KEYWORDS = {"assign", "always", "posedge", "negedge", "or", "if", "else", "begin", "end", "reg", "wire",
            "module", "endmodule", "input", "output", "inout", "parameter", "localparam", "initial"}
IDENT = re.compile(r"(?<!['\w])[A-Za-z_][A-Za-z0-9_$]*")
TARGET = re.compile(r"(?:\bassign\s+([A-Za-z_][\w$]*)\s*(?:\[[^\]]*\])?\s*=)|(?:([A-Za-z_][\w$]*)\s*(?:\[[^\]]*\])?\s*<=)")


class TextFile:
    kind = "text"

    def __init__(self, path):
        self.path = Path(path)
        self.lines = self.path.read_text(errors="replace").splitlines()
        self.dirty = False
        self._deps = None

    def search(self, query, regex=False, case=False, whole=False, fields=None, limit=20000):
        ok, _ = matcher(query, regex, case, whole)
        hits = []
        for i, line in enumerate(self.lines):
            if line is not None and ok(line):
                hits.append(Hit("line", "", f"{i + 1}", line.strip(), i))
                if len(hits) >= limit:
                    break
        return hits

    def count(self, query, **kw):
        return len(self.search(query, **kw))

    def set_line(self, i, text):
        self.lines[i] = text
        self.dirty, self._deps = True, None

    def delete_line(self, i):
        self.lines[i] = None
        self.dirty, self._deps = True, None

    def replace_in_values(self, hits, query, repl, regex=False, case=False):
        _, rx = matcher(query, regex, case)
        n = 0
        for h in hits:
            old = self.lines[h.line]
            if old is None:
                continue
            new = rx.sub(repl if regex else repl.replace("\\", "\\\\"), old)
            if new != old:
                self.set_line(h.line, new)
                n += 1
        return n

    def delete_hits(self, hits):
        for h in hits:
            self.delete_line(h.line)
        return len(hits)

    def text(self):
        return "\n".join(l for l in self.lines if l is not None) + "\n"

    def save(self, path=None, backup=True, validate=True):
        path = Path(path) if path else self.path
        if backup and path.exists():
            shutil.copyfile(path, str(path) + ".bak")
        path.write_text(self.text(), newline="\n")
        self.dirty = False
        return False

    # ------------------------------------------------------------------ relations from assignments
    def _build(self):
        up, down, where = {}, {}, {}
        for i, line in enumerate(self.lines):
            if not line or ("=" not in line):
                continue
            code = line.split("//")[0]
            targets = {a or b for a, b in TARGET.findall(code)}
            if not targets:
                continue
            ids = {x for x in IDENT.findall(code) if x not in KEYWORDS} - targets
            for t in targets:
                up.setdefault(t, set()).update(ids)
                where.setdefault(t, []).append(i)
                for x in ids:
                    down.setdefault(x, set()).add(t)
        self._deps = (up, down, where)

    def element_of(self, hit_or_name):
        if isinstance(hit_or_name, Hit):
            if self._deps is None:
                self._build()
            code = (self.lines[hit_or_name.line] or "").split("//")[0]
            t = TARGET.findall(code)
            if t:
                return t[0][0] or t[0][1]
            ids = [x for x in IDENT.findall(code) if x not in KEYWORDS]
            return ids[0] if ids else None
        return hit_or_name

    def parents(self, e, shared=True):
        if self._deps is None:
            self._build()
        return [(x, "", "") for x in sorted(self._deps[0].get(e, ()))]

    def children(self, e):
        if self._deps is None:
            self._build()
        return [(x, "", "") for x in sorted(self._deps[1].get(e, ()))]

    def chain(self, e, direction="up", depth=3, shared=False, max_nodes=50000):
        seen, levels, frontier = {e}, [], [e]
        for _ in range(depth):
            nxt = []
            for x in frontier:
                for y, _, _ in (self.parents(x) if direction == "up" else self.children(x)):
                    if y not in seen:
                        seen.add(y)
                        nxt.append(y)
            if not nxt:
                break
            levels.append(sorted(nxt))
            if len(seen) > max_nodes:
                break
            frontier = nxt
        return levels

    def find_path(self, child, parent, depth=12, shared=False):
        start, goal = self.element_of(child), self.element_of(parent)
        if not start or not goal:
            return None
        prev, q = {start: None}, deque([(start, 0)])
        while q:
            x, d = q.popleft()
            if x == goal and x != start:
                out = [x]
                while prev[out[-1]] is not None:
                    out.append(prev[out[-1]])
                return [(n, None) for n in out]
            if d < depth:
                for y, _, _ in self.parents(x):
                    if y not in prev:
                        prev[y] = x
                        q.append((y, d + 1))
        return None

    def describe(self, e):
        if self._deps is None:
            self._build()
        return {"element": e, "type": "signal",
                "params": {f"line {i + 1}": self.lines[i].strip() for i in self._deps[2].get(e, [])[:20]
                           if self.lines[i] is not None}}


def open_file(path):
    """NAME.v (site netlist) -> SiteNetlist, anything else -> TextFile."""
    p = Path(path)
    if p.suffix == ".v" and not p.name.endswith(("_rtl.v", "_sim.v")):
        try:
            return SiteNetlist(p)
        except ValueError:
            pass
    return TextFile(p)


def main(argv):
    flags = [a for a in argv if a.startswith("--")]
    args = [a for a in argv if not a.startswith("--")]
    if len(args) < 2:
        print(__doc__)
        return 2

    def opt(name, default):
        return int(argv[argv.index(name) + 1]) if name in argv else default
    args = [a for a in args if not (a.isdigit() and argv[argv.index(a) - 1] in ("--up", "--down"))]
    f = open_file(args[0])
    hits = f.search(args[1], regex="--regex" in flags, case="--case" in flags)
    print(f"{len(hits)} hits in {f.path.name} ({f.kind})")
    for h in hits[:200]:
        print(f"  [{h.kind}] {h.inst} {h.key} {h.value}")
    if hits and ("--up" in flags or "--down" in flags):
        e = f.element_of(hits[0])
        for d, n in (("up", opt("--up", 0)), ("down", opt("--down", 0))):
            if n:
                lv = f.chain(e, d, n)
                print(f"{e} {'parents' if d == 'up' else 'children'}: {sum(map(len, lv))} in {len(lv)} levels")
                for i, l in enumerate(lv, 1):
                    print(f"  level {i}: {len(l)}  {' '.join(l[:12])}{' ...' if len(l) > 12 else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
