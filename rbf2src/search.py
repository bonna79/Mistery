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
    - LUT_MASK__n values decoded to readable logic: the boolean expression of each ALM output over its
      real input pins (unconnected pins = 1, as in the simulation model) and a plain description
  LAB / MLAB blocks are traced per ALM: port X_bN and parameter NAME__N belong to ALM N ("INST#bN").
  Ports without _bN on a LAB (clocks, enables, clears) are shared by all its ALMs.

* any other text file (NAME_rtl.v, NAME_sim.v, ...) -> TextFile
    - search lines, change a line, delete a line, replace in all hits
    - relations from `assign X = ...;` and `X <= ...;` statements (X depends on every identifier
      on the right hand side). Edits here do not go into REBUILD RBF (that reads NAME.v only).

Command line:
  python search.py FILE QUERY [--regex] [--case] [--logic] [--up N] [--down N]
"""
import json, re, shutil, sys
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "netlist"))
import sitev  # noqa: E402
import alm as almm  # noqa: E402
from rtlv import sop  # noqa: E402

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

    def logic(self, hit_or_elem):
        """alm_logic() for a LUT_MASK hit or an 'INST#bN' element, else None."""
        if isinstance(hit_or_elem, Hit):
            if hit_or_elem.kind != "param":
                return None
            m = re.fullmatch(r"LUT_MASK__(\d)", hit_or_elem.key)
            inst, a = hit_or_elem.inst, m and int(m.group(1))
        else:
            inst, _, b = hit_or_elem.partition("#b")
            a = int(b) if b.isdigit() else None
        if a is None or inst not in self.insts:
            return None
        return alm_logic(self.insts[inst], a)

    def describe(self, e):
        inst = self.insts.get(e.split("#")[0])
        alm = ALM_PORT.search(e.replace("#", "_")) if "#b" in e else None
        params = {}
        if inst:
            params = {k: v for k, v in inst.params.items()
                      if not alm or ALM_PARAM.search(k) is None or ALM_PARAM.search(k).group(1) == alm.group(1)}
        return {"element": e, "type": inst.type if inst else "?", "params": params}


# ============================================================================ LUT_MASK -> readable logic

def _lang():
    """'it' or 'en' for the plain-language texts: MISTERY_LANG, else the system language."""
    import locale, os, subprocess
    v = os.environ.get("MISTERY_LANG") or os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") \
        or os.environ.get("LANG") or ""
    if not v and sys.platform == "darwin":       # apps started from Finder get no LANG
        try:
            v = subprocess.run(["defaults", "read", "-g", "AppleLanguages"], capture_output=True, text=True,
                               timeout=2).stdout.replace("(", "").strip().strip('"')
        except Exception:
            v = ""
    if not v:
        try:
            v = locale.getlocale()[0] or ""
        except Exception:
            v = ""
    return "it" if v.lower().startswith("it") else "en"


LANG = _lang()
TXT = {
    "it": {"const": "sempre {v} (costante)", "copy": "copia di {a}", "not": "NOT {a} (invertitore)",
           "and": "AND di {l}", "only_true": "vera solo quando {c}", "or": "OR di {l}", "nand": "NAND di {l}",
           "only_false": "falsa solo quando {c}", "xor": "XOR di {l} (parità)", "xnor": "XNOR di {l} (uguaglianza)",
           "mux": "multiplexer: se {s}=1 allora {a}, altrimenti {b}", "func": "funzione di {n} ingressi, vera in {k} casi su {t}",
           "constant": "costante {v}", "top": "alta", "bottom": "bassa", "op_u": "operando u", "op_v": "operando v",
           "sum": "somma", "adder": "sommatore",
           "adder_text": "sommatore: somma = u XOR v XOR riporto, riporto verso l'ALM successiva",
           "ram": "MLAB usata come RAM: LUT_MASK è il contenuto della memoria, non una funzione logica",
           "nothex": "valore non esadecimale", "tf": "TF (feedback FF alto)", "bf": "BF (feedback FF basso)",
           "mode": "modo", "output": "uscita", "inputs": "ingressi", "from": "da",
           "foot": "Pin non collegati valgono 1, come nel modello di simulazione. Le funzioni sono quelle delle "
                   "uscite combinatorie, prima dei flip-flop.",
           "pick": "seleziona un risultato LUT_MASK__n (o un elemento ALM LAB_x_y#bN) per vederne la logica."},
    "en": {"const": "always {v} (constant)", "copy": "copy of {a}", "not": "NOT {a} (inverter)",
           "and": "AND of {l}", "only_true": "true only when {c}", "or": "OR of {l}", "nand": "NAND of {l}",
           "only_false": "false only when {c}", "xor": "XOR of {l} (parity)", "xnor": "XNOR of {l} (equality)",
           "mux": "multiplexer: if {s}=1 then {a}, else {b}", "func": "function of {n} inputs, true in {k} of {t} cases",
           "constant": "constant {v}", "top": "top", "bottom": "bottom", "op_u": "operand u", "op_v": "operand v",
           "sum": "sum", "adder": "adder",
           "adder_text": "adder: sum = u XOR v XOR carry, carry out to the next ALM",
           "ram": "MLAB used as RAM: LUT_MASK is the memory content, not a logic function",
           "nothex": "not a hex value", "tf": "TF (top FF feedback)", "bf": "BF (bottom FF feedback)",
           "mode": "mode", "output": "output", "inputs": "inputs", "from": "from",
           "foot": "Unconnected pins read 1, as in the simulation model. These are the combinational outputs, "
                   "before the flip-flops.",
           "pick": "select a LUT_MASK__n hit (or an ALM element LAB_x_y#bN) to see its logic."},
}


def T(key, **kw):
    return TXT[LANG][key].format(**kw)


PIN_NAMES = {"TF": "tf", "BF": "bf"}


def tt_info(tt, names):
    """Truth table over names -> plain description (Italian)."""
    n = len(names)
    size = 1 << n
    full = (1 << size) - 1
    ones = bin(tt & full).count("1")
    if tt & full == 0:
        return T("const", v=0)
    if tt & full == full:
        return T("const", v=1)
    if n == 1:
        return T("copy", a=names[0]) if tt & full == 0b10 else T("not", a=names[0])
    if ones == 1:
        j = (tt & full).bit_length() - 1
        if j == size - 1:
            return T("and", l=", ".join(names))
        return T("only_true", c=", ".join(f"{x}={j >> i & 1}" for i, x in enumerate(names)))
    if ones == size - 1:
        j = ((~tt) & full).bit_length() - 1
        if j == 0:
            return T("or", l=", ".join(names))
        if j == size - 1:
            return T("nand", l=", ".join(names))
        return T("only_false", c=", ".join(f"{x}={j >> i & 1}" for i, x in enumerate(names)))
    par = sum(1 << j for j in range(size) if bin(j).count("1") % 2)
    if tt & full == par:
        return T("xor", l=", ".join(names))
    if tt & full == full ^ par:
        return T("xnor", l=", ".join(names))
    if n == 3:   # 2:1 multiplexer: s ? a : b
        for si in range(3):
            o = [i for i in range(3) if i != si]
            for ai, bi in (o, o[::-1]):
                if all(((tt >> j) & 1) == ((j >> ai) & 1 if (j >> si) & 1 else (j >> bi) & 1) for j in range(8)):
                    return T("mux", s=names[si], a=names[ai], b=names[bi])
    return T("func", n=n, k=ones, t=size)


def _reduce(f, names):
    """Evaluate f over all combinations, drop inputs that do not matter -> (tt, names)."""
    n = len(names)
    tt = 0
    for j in range(1 << n):
        if f({x: (j >> i) & 1 for i, x in enumerate(names)}):
            tt |= 1 << j
    keep = [i for i in range(n) if any(((tt >> j) & 1) != ((tt >> (j ^ (1 << i))) & 1) for j in range(1 << n))]
    if len(keep) == n:
        return tt, names
    tt2 = 0
    for j2 in range(1 << len(keep)):
        j = sum(((j2 >> k) & 1) << i for k, i in enumerate(keep))
        tt2 |= ((tt >> j) & 1) << j2
    return tt2, [names[i] for i in keep]


def alm_logic(inst, a):
    """Readable logic of ALM a of a LAB/MLAB Inst: mode, and per output half the expression over its real
    inputs (pins with no wire are taken as 1, like the simulation model), plain description, input wires."""
    p = inst.params
    if inst.type not in ALM_TYPES or f"LUT_MASK__{a}" not in p:
        return None
    raw = p[f"LUT_MASK__{a}"]
    tm, bm = p.get(f"TMODE__{a}", "D_E"), p.get(f"BMODE__{a}", "C_E")
    res = {"alm": a, "hex": raw, "tmode": tm, "bmode": bm, "outputs": [], "inputs": {}}
    if tm == "RAM":
        res["note"] = T("ram")
        return res
    try:
        m = almm.lab_mask(int(raw.replace(".", ""), 16), inst.type)
    except ValueError:
        res["note"] = T("nothex")
        return res
    wires = {port: w for port, w in inst.ports}
    arith = p.get(f"ARITH_SEL__{a}", "LUT") == "ADDER"
    res["arith"] = arith
    for half in (0, 1):
        cand = ["A", "B", "C", "D", "E0", "F0", "E1", "F1", "TF", "BF"]   # unused ones are dropped by _reduce
        free = [x for x in cand if x in ("TF", "BF") or f"{x}_b{a}" in wires]
        const = {x: 1 for x in cand if x not in free}
        short = T("top") if half == 0 else T("bottom")
        label = f"{short} (comb{half})"
        if arith:
            for k, nm in ((0, T("op_u")), (1, T("op_v"))):
                f = lambda v, k=k: almm.adder_inputs(m, tm, bm, half, {**const, **v})[k]
                tt, names = _reduce(f, free)
                res["outputs"].append({"name": f"{label} {nm}", "short": short, "sum": False,
                                       "expr": sop(tt, names) if names else str(tt & 1),
                                       "text": tt_info(tt, names) if names else T("constant", v=tt & 1)})
            res["outputs"].append({"name": f"{label} {T('sum')}", "short": short, "sum": True,
                                   "expr": "u ^ v ^ carry_in", "text": T("adder_text")})
        else:
            f = lambda v: almm.comb(m, tm, bm, half, {**const, **v})
            tt, names = _reduce(f, free)
            res["outputs"].append({"name": label, "short": short, "sum": False,
                                   "expr": sop(tt, names) if names else str(tt & 1),
                                   "text": tt_info(tt, names) if names else T("constant", v=tt & 1)})
        for x in names if not arith else free:
            res["inputs"][x] = wires.get(f"{x}_b{a}", T(PIN_NAMES[x]) if x in PIN_NAMES else "")
    return res


def logic_short(res):
    """One-line summary for a results column."""
    if not res:
        return ""
    if "note" in res:
        return res["note"].split(":")[0]
    if res.get("arith"):
        return T("adder")
    return "  |  ".join(f"{o['short']}: {o['expr']}" for o in res["outputs"] if not o["sum"])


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
        r = f.logic(h) if "--logic" in flags and f.kind == "site" else None
        for o in (r or {}).get("outputs", []):
            print(f"      {o['name']} = {o['expr']}   ({o['text']})")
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
