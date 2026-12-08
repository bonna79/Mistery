#!/usr/bin/env python3
"""SEARCH / EDIT window of the Mistery GUI (logic in search.py).

Open NAME.v (or any other output file), type what to look for, then:
  EDIT / DELETE / CLEAR BLOCK / REPLACE IN HITS / DELETE ALL HITS   change the file in memory
  PARENTS / CHILDREN                                                 dependency chain, level by level
  IS CHILD OF                                                        is the selection driven by that block?
  SAVE / SAVE AS                                                     write it (a .bak copy is kept)
Standalone: python rbf2src/search_gui.py [FILE]
"""
import sys, threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

sys.path.insert(0, str(Path(__file__).resolve().parent))
import search  # noqa: E402

# monospace font that exists on each system (Consolas is Windows only)
FONT = "Consolas" if sys.platform == "win32" else "Menlo" if sys.platform == "darwin" else "DejaVu Sans Mono"
BG, PANEL, EDGE = "#030603", "#07100a", "#1d4d1d"
GREEN, CYAN, MAGENTA, DIM, WHITE = "#39ff14", "#00dcff", "#ff00aa", "#2f8f2f", "#d8ffd0"
MONO = (FONT, 10)
MONO_B = (FONT, 10, "bold")
SHOW_MAX = 5000
FIELDS = (("inst", "BLOCK"), ("type", "TYPE"), ("param", "PARAM"), ("value", "VALUE"), ("wire", "WIRE"))


def style(root):
    s = ttk.Style(root)
    s.configure("Treeview", background="#000000", fieldbackground="#000000", foreground=GREEN, font=(FONT, 9),
                bordercolor=EDGE, rowheight=18)
    s.map("Treeview", background=[("selected", "#0d3a0d")], foreground=[("selected", CYAN)])
    s.configure("Treeview.Heading", background=PANEL, foreground=CYAN, font=MONO_B, bordercolor=EDGE)


class SearchWindow(tk.Toplevel):
    def __init__(self, master, path=None):
        super().__init__(master)
        self.title("Mistery :: SEARCH / EDIT")
        self.configure(bg=BG)
        self.geometry("1280x820")
        self.minsize(1000, 640)
        style(self)
        self.doc, self.hits, self.elem = None, [], None
        self.file = tk.StringVar(value=str(path or ""))
        self.query = tk.StringVar()
        self.repl = tk.StringVar()
        self.parent_q = tk.StringVar()
        self.regex, self.case, self.whole = tk.BooleanVar(), tk.BooleanVar(), tk.BooleanVar()
        self.shared = tk.BooleanVar(value=False)
        self.depth = tk.IntVar(value=3)
        self.fields = {k: tk.BooleanVar(value=True) for k, _ in FIELDS}
        self._build()
        self.protocol("WM_DELETE_WINDOW", self._close)
        if path:
            self.after(50, self._load)

    # ------------------------------------------------------------------ layout
    def _check(self, parent, text, var):
        return tk.Checkbutton(parent, text=text, variable=var, bg=BG, fg=GREEN, selectcolor="#000000",
                              activebackground=BG, activeforeground=CYAN, font=MONO_B, bd=0, highlightthickness=0)

    def _build(self):
        f = ttk.Frame(self, padding=(12, 10))
        f.pack(fill="both", expand=True)
        f.columnconfigure(1, weight=1)

        ttk.Label(f, text="[ FILE ]", foreground=CYAN).grid(row=0, column=0, sticky="w", padx=(0, 8))
        ttk.Entry(f, textvariable=self.file, font=MONO).grid(row=0, column=1, sticky="ew")
        ttk.Button(f, text="OPEN", command=self._pick).grid(row=0, column=2, padx=(8, 0))

        ttk.Label(f, text="[ SEARCH ]", foreground=CYAN).grid(row=1, column=0, sticky="w", padx=(0, 8), pady=6)
        e = ttk.Entry(f, textvariable=self.query, font=MONO)
        e.grid(row=1, column=1, sticky="ew", pady=6)
        e.bind("<Return>", lambda _: self._find())
        ttk.Button(f, text=">> FIND <<", style="Go.TButton", command=self._find).grid(row=1, column=2, padx=(8, 0))

        opts = ttk.Frame(f)
        opts.grid(row=2, column=0, columnspan=3, sticky="w")
        for t, v in (("REGEX", self.regex), ("MATCH CASE", self.case), ("WHOLE WORD", self.whole)):
            self._check(opts, t, v).pack(side="left", padx=(0, 10))
        ttk.Label(opts, text="  in:", style="Dim.TLabel").pack(side="left")
        self.field_boxes = []
        for k, t in FIELDS:
            c = self._check(opts, t, self.fields[k])
            c.pack(side="left", padx=(6, 0))
            self.field_boxes.append(c)

        pw = tk.PanedWindow(f, orient="horizontal", bg=EDGE, sashwidth=4, bd=0)
        pw.grid(row=3, column=0, columnspan=3, sticky="nsew", pady=8)
        f.rowconfigure(3, weight=1)

        # results
        left = ttk.Frame(pw)
        self.count = ttk.Label(left, text="[*] open a file: NAME.v (rebuildable) or _rtl.v / _sim.v (text)",
                               style="Status.TLabel")
        self.count.pack(anchor="w")
        cols = ("kind", "block", "alm", "key", "value", "logic")
        self.tree = ttk.Treeview(left, columns=cols, show="headings", selectmode="extended")
        for c, w in zip(cols, (50, 110, 36, 120, 150, 330)):
            self.tree.heading(c, text=c.upper())
            self.tree.column(c, width=w, stretch=c in ("value", "logic"))
        sb = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda _: self._on_select())
        self.tree.bind("<Double-1>", lambda _: self._edit())
        pw.add(left, minsize=480)

        # relations
        right = ttk.Frame(pw, style="Panel.TFrame", padding=(8, 6))
        self.elem_lbl = ttk.Label(right, text="┌─[ RELATIONS ] select a hit", style="Panel.TLabel")
        self.elem_lbl.pack(anchor="w")
        row = ttk.Frame(right, style="Panel.TFrame")
        row.pack(fill="x", pady=4)
        ttk.Button(row, text="▲ PARENTS", command=lambda: self._chain("up")).pack(side="left")
        ttk.Button(row, text="▼ CHILDREN", command=lambda: self._chain("down")).pack(side="left", padx=6)
        ttk.Label(row, text="levels", style="PanelDim.TLabel").pack(side="left")
        tk.Spinbox(row, from_=1, to=50, width=3, textvariable=self.depth, bg="#000000", fg=WHITE,
                   buttonbackground=PANEL, font=MONO, insertbackground=GREEN).pack(side="left", padx=4)
        tk.Checkbutton(right, text="follow clocks / enables / clears",
                       variable=self.shared, bg=PANEL, fg=GREEN, selectcolor="#000000", activebackground=PANEL,
                       font=(FONT, 9), bd=0, highlightthickness=0).pack(anchor="w", pady=(0, 4))
        row2 = ttk.Frame(right, style="Panel.TFrame")
        row2.pack(fill="x", pady=(0, 4))
        ttk.Label(row2, text="IS CHILD OF", style="Panel.TLabel").pack(side="left")
        pe = ttk.Entry(row2, textvariable=self.parent_q, font=MONO)
        pe.pack(side="left", fill="x", expand=True, padx=6)
        pe.bind("<Return>", lambda _: self._is_child())
        ttk.Button(row2, text="CHECK", command=self._is_child).pack(side="left")
        self.rel = ttk.Treeview(right, columns=("via",), show="tree headings", selectmode="browse")
        self.rel.heading("#0", text="ELEMENT")
        self.rel.heading("via", text="WIRE / PORT")
        self.rel.column("#0", width=260)
        self.rel.column("via", width=240)
        self.rel.pack(fill="both", expand=True)
        self.rel.bind("<Double-1>", lambda _: self._open_rel())
        ttk.Label(right, text="double-click an element: list its parameters", style="PanelDim.TLabel").pack(anchor="w")
        ttk.Label(right, text="┌─[ LOGIC ] LUT_MASK: hex / boolean / plain", style="PanelDim.TLabel").pack(anchor="w", pady=(6, 0))
        self.logic_txt = tk.Text(right, height=13, wrap="word", font=(FONT, 9), bg="#000000", fg=GREEN, bd=0,
                                 highlightthickness=1, highlightbackground=EDGE, padx=6, pady=4)
        self.logic_txt.tag_configure("h", foreground=CYAN)
        self.logic_txt.tag_configure("x", foreground=WHITE)
        self.logic_txt.tag_configure("d", foreground=DIM)
        self.logic_txt.pack(fill="both", expand=False)
        self.logic_txt.configure(state="disabled")
        pw.add(right, minsize=380)

        # actions
        bar = ttk.Frame(f)
        bar.grid(row=4, column=0, columnspan=3, sticky="ew")
        self.btns = {}
        for key, text, cmd in (("edit", "EDIT", self._edit), ("del", "DELETE", self._delete),
                               ("clear", "CLEAR BLOCK", self._clear)):
            b = ttk.Button(bar, text=text, command=cmd)
            b.pack(side="left", padx=(0, 6))
            self.btns[key] = b
        ttk.Label(bar, text=" replace with", style="Dim.TLabel").pack(side="left")
        ttk.Entry(bar, textvariable=self.repl, font=MONO, width=18).pack(side="left", padx=6)
        ttk.Button(bar, text="REPLACE IN HITS", command=self._replace).pack(side="left")
        ttk.Button(bar, text="DELETE ALL HITS", command=self._delete_all).pack(side="left", padx=6)
        ttk.Button(bar, text="SAVE AS", command=lambda: self._save(True)).pack(side="right")
        ttk.Button(bar, text="SAVE", style="Go.TButton", command=self._save).pack(side="right", padx=6)
        self.status = ttk.Label(f, text="", style="Status.TLabel")
        self.status.grid(row=5, column=0, columnspan=3, sticky="w", pady=(8, 0))

    def _say(self, text, ok=True):
        self.status.configure(text=text, foreground=GREEN if ok else MAGENTA)

    # ------------------------------------------------------------------ file
    def _pick(self):
        p = filedialog.askopenfilename(parent=self, title="Open a Mistery output file",
                                       filetypes=[("Verilog", "*.v"), ("All files", "*.*")])
        if p:
            self.file.set(p)
            self._load()

    def _load(self):
        if self.doc and self.doc.dirty and not messagebox.askyesno(
                "Mistery", "Unsaved changes will be lost. Open anyway?", parent=self):
            return
        p = self.file.get().strip().strip('"')
        if not Path(p).is_file():
            messagebox.showerror("Mistery", f"File not found:\n{p}", parent=self)
            return
        self._say(f"[>] reading {Path(p).name} ...")
        self.configure(cursor="watch")

        box = {}

        def work():     # no Tk calls in the thread (Tk is not thread safe, macOS least of all)
            try:
                box["doc"] = search.open_file(p)
            except Exception as e:
                box["err"] = str(e)

        def poll():
            if t.is_alive():
                self.after(50, poll)
            elif "doc" in box:
                self._loaded(box["doc"])
            else:
                self.configure(cursor="")
                self._say(f"[!] {box.get('err', 'could not read the file')}", False)
        t = threading.Thread(target=work, daemon=True)
        t.start()
        self.after(50, poll)

    def _loaded(self, doc):
        self.configure(cursor="")
        self.doc, self.hits, self.elem = doc, [], None
        self.tree.delete(*self.tree.get_children())
        self.rel.delete(*self.rel.get_children())
        site = doc.kind == "site"
        for c in self.field_boxes:
            c.configure(state="normal" if site else "disabled")
        self.btns["clear"].configure(state="normal" if site else "disabled")
        if site:
            side = "sidecar found: saves are checked for rebuild" if doc.sidecar_path.is_file() \
                else "WARNING no sidecar next to it: saves can not be checked"
            self.count.configure(text=f"[+] {doc.path.name}: {len(doc.insts):,} blocks, {len(doc.wires):,} wires "
                                      f"(rebuildable source, {side})")
        else:
            self.count.configure(text=f"[+] {doc.path.name}: {len(doc.lines):,} lines (text mode: edits do not "
                                      "go into REBUILD RBF, which reads NAME.v)")
        self._say("[*] type a search and press FIND.")

    # ------------------------------------------------------------------ search
    def _find(self):
        if not self.doc:
            return self._say("[!] open a file first.", False)
        q = self.query.get()
        if not q:
            return
        fields = tuple(k for k, v in self.fields.items() if v.get())
        try:
            self.hits = self.doc.search(q, regex=self.regex.get(), case=self.case.get(), whole=self.whole.get(),
                                        fields=fields)
        except Exception as e:
            return self._say(f"[!] bad search: {e}", False)
        self._show_hits(f"{len(self.hits):,} hits for '{q}'")

    def _show_hits(self, label):
        self.tree.delete(*self.tree.get_children())
        for i, h in enumerate(self.hits[:SHOW_MAX]):
            self.tree.insert("", "end", iid=str(i), values=self._row(h))
        self._fill_token = getattr(self, "_fill_token", 0) + 1
        self.after(10, self._fill_logic, self._fill_token, 0)
        more = f" (showing first {SHOW_MAX:,})" if len(self.hits) > SHOW_MAX else ""
        blocks = len({h.inst for h in self.hits if h.inst})
        self.count.configure(text=f"[+] {label}" + (f" in {blocks:,} blocks" if blocks else "") + more)

    def _row(self, h, logic=""):
        alm = ""
        if self.doc.kind == "site" and h.inst:
            e = self.doc.element_of(h)
            alm = e.split("#b")[1] if e and "#b" in e else ""
        return (h.kind, h.inst, alm, h.key, h.value, logic)

    def _logic_of(self, h):
        if self.doc.kind != "site" or h.kind != "param" or not h.key.startswith("LUT_MASK__"):
            return None
        try:
            return self.doc.logic(h)
        except Exception as e:      # never break the list on an odd value
            return {"note": f"not decoded: {e}"}

    def _fill_logic(self, token, start, chunk=25):
        """Fill the LOGIC column a few rows at a time so the window stays responsive."""
        if token != self._fill_token or not self.doc:
            return
        end = min(start + chunk, len(self.hits), SHOW_MAX)
        for i in range(start, end):
            r = self._logic_of(self.hits[i])
            if r and self.tree.exists(str(i)):
                self.tree.set(str(i), "logic", search.logic_short(r))
        if end < min(len(self.hits), SHOW_MAX):
            self.after(1, self._fill_logic, token, end)

    def _selected(self):
        return [self.hits[int(i)] for i in self.tree.selection()]

    def _refresh_rows(self, hits):
        for i in self.tree.selection():
            h = self.hits[int(i)]
            if h in hits:
                self.tree.item(i, values=self._row(h, search.logic_short(self._logic_of(h))))
        self._on_select()

    # ------------------------------------------------------------------ edit
    def _edit(self):
        sel = self._selected()
        if len(sel) != 1:
            return self._say("[!] select one hit to edit.", False)
        h = sel[0]
        if h.kind == "line":
            new = simpledialog.askstring("EDIT LINE", f"line {h.key}:", initialvalue=self.doc.lines[h.line],
                                         parent=self)
            if new is None:
                return
            self.doc.set_line(h.line, new)
            h.value = new.strip()
        elif h.kind == "param":
            new = simpledialog.askstring("EDIT PARAMETER", f"{h.inst} . {h.key} =", initialvalue=h.value, parent=self)
            if new is None:
                return
            try:
                self.doc.set_param(h.inst, h.key, new)
            except ValueError as e:
                return self._say(f"[!] {e}", False)
            h.value = new
        else:
            return self._say("[!] only parameters (or lines in text mode) can be edited. "
                             "Wires and blocks can not be renamed: the rebuild would refuse them.", False)
        self._refresh_rows([h])
        self._say(f"[+] changed {h.inst} {h.key}. not saved yet.")

    def _delete(self):
        sel = [h for h in self._selected() if h.kind in ("param", "line")]
        if not sel:
            return self._say("[!] select parameters (or lines) to delete.", False)
        what = "lines" if sel[0].kind == "line" else "parameters (they go back to the bitstream default)"
        if not messagebox.askyesno("DELETE", f"Delete {len(sel)} {what}?", parent=self):
            return
        n = self.doc.delete_hits(sel)
        self._drop(sel)
        self._say(f"[+] deleted {n}. not saved yet.")

    def _drop(self, gone):
        gone = {id(h) for h in gone}
        self.hits = [h for h in self.hits if id(h) not in gone]
        self._show_hits(f"{len(self.hits):,} hits left")

    def _clear(self):
        sel = self._selected()
        blocks = sorted({h.inst for h in sel if h.inst and h.inst in getattr(self.doc, "insts", {})})
        if not blocks:
            return self._say("[!] select hits of the blocks to clear.", False)
        if not messagebox.askyesno("CLEAR BLOCK", f"Delete every parameter of {len(blocks)} block(s)?\n"
                                   + "\n".join(blocks[:10]) + ("\n..." if len(blocks) > 10 else "")
                                   + "\n\nThe blocks keep their connections; all their settings go to default.",
                                   parent=self):
            return
        n = sum(self.doc.clear_inst(b) for b in blocks)
        self._drop([h for h in self.hits if h.kind == "param" and h.inst in blocks])
        self._say(f"[+] cleared {len(blocks)} blocks ({n} parameters). not saved yet.")

    def _replace(self):
        if not self.hits:
            return self._say("[!] find something first.", False)
        targets = self._selected() or self.hits
        scope = "selected" if self._selected() else "all"
        if not messagebox.askyesno("REPLACE", f"Replace '{self.query.get()}' with '{self.repl.get()}' in {scope} "
                                   f"{len(targets)} hits?", parent=self):
            return
        try:
            n = self.doc.replace_in_values(targets, self.query.get(), self.repl.get(), self.regex.get(),
                                           self.case.get())
        except Exception as e:
            return self._say(f"[!] {e}", False)
        for h in targets:   # refresh the shown values
            if h.kind == "param":
                h.value = self.doc.insts[h.inst].params.get(h.key, "")
            elif h.kind == "line":
                h.value = (self.doc.lines[h.line] or "").strip()
        self._show_hits(f"{n} changed")
        self._say(f"[+] replaced in {n} hits. not saved yet.")

    def _delete_all(self):
        sel = [h for h in self.hits if h.kind in ("param", "line")]
        if not sel:
            return self._say("[!] nothing deletable in the hits.", False)
        if not messagebox.askyesno("DELETE ALL HITS", f"Delete all {len(sel)} hits?", parent=self):
            return
        n = self.doc.delete_hits(sel)
        self._drop(sel)
        self._say(f"[+] deleted {n}. not saved yet.")

    def _save(self, ask=False):
        if not self.doc:
            return
        path = self.doc.path
        if ask:
            p = filedialog.asksaveasfilename(parent=self, title="Save as", initialfile=path.stem + "_mod" + path.suffix,
                                             defaultextension=path.suffix)
            if not p:
                return
            path = Path(p)
        try:
            checked = self.doc.save(path)
        except Exception as e:
            messagebox.showerror("Mistery", f"Not saved: the source would not rebuild.\n\n{e}", parent=self)
            return self._say("[!] not saved.", False)
        note = " :: rebuild check ok, use REBUILD RBF" if checked else ""
        self._say(f"[+] saved {path.name} (previous version in {path.name}.bak){note}")

    def _close(self):
        if self.doc and self.doc.dirty and not messagebox.askyesno(
                "Mistery", "Unsaved changes will be lost. Close anyway?", parent=self):
            return
        self.destroy()

    # ------------------------------------------------------------------ relations
    def _on_select(self):
        sel = self._selected()
        if len(sel) == 1 and self.doc:
            e = self.doc.element_of(sel[0])
            if e:
                self._set_elem(e)
            self._show_logic(self._logic_of(sel[0]) or (self.doc.logic(e) if e and self.doc.kind == "site" else None))

    def _show_logic(self, r):
        t = self.logic_txt
        t.configure(state="normal")
        t.delete("1.0", "end")
        if not r:
            t.insert("end", "select a LUT_MASK__n hit (or an ALM element LAB_x_y#bN) to see its logic.", "d")
        else:
            t.insert("end", f"ALM {r.get('alm', '')}  hex ", "h")
            t.insert("end", f"{r.get('hex', '')}\n", "x")
            t.insert("end", f"modo  TMODE={r.get('tmode', '')}  BMODE={r.get('bmode', '')}"
                            + ("  (sommatore)" if r.get("arith") else "") + "\n", "d")
            if "note" in r:
                t.insert("end", r["note"] + "\n", "x")
            for o in r.get("outputs", []):
                t.insert("end", f"\nuscita {o['name']}\n", "h")
                t.insert("end", f"  = {o['expr']}\n", "x")
                t.insert("end", f"  {o['text']}\n")
            if r.get("inputs"):
                t.insert("end", "\ningressi\n", "h")
                for pin, w in r["inputs"].items():
                    d = self.doc.driver.get(w) if self.doc.kind == "site" else None
                    t.insert("end", f"  {pin:<3} <- {w}" + (f"  (da {d[2]})" if d else "") + "\n")
            t.insert("end", "\nPin non collegati valgono 1, come nel modello di simulazione. "
                            "Le funzioni sono quelle delle uscite combinatorie, prima dei flip-flop.", "d")
        t.configure(state="disabled")

    def _set_elem(self, e):
        self.elem = e
        d = self.doc.describe(e)
        np = len(self.doc.parents(e, True))
        nc = len(self.doc.children(e))
        self.elem_lbl.configure(text=f"┌─[ {e} ]  {d['type']}  ::  {np} parents  {nc} children")

    def _chain(self, direction):
        if not self.elem:
            return self._say("[!] select a hit first.", False)
        e, depth = self.elem, max(1, int(self.depth.get() or 1))
        self.rel.delete(*self.rel.get_children())
        first = self.doc.parents(e, True) if direction == "up" else self.doc.children(e)
        levels = self.doc.chain(e, direction, depth, shared=self.shared.get())
        word = "PARENTS" if direction == "up" else "CHILDREN"
        total = sum(map(len, levels))
        root = self.rel.insert("", "end", text=f"{e}  {word}: {total} in {len(levels)} levels", open=True)
        l1 = self.rel.insert(root, "end", text=f"level 1 ({len(first)} links)", open=True)
        for x, w, port in first[:SHOW_MAX]:
            self.rel.insert(l1, "end", text=x, values=(f"{w} .{port}" if w else "",))
        for i, lv in enumerate(levels[1:], 2):
            node = self.rel.insert(root, "end", text=f"level {i} ({len(lv)})", open=i <= 2)
            for x in lv[:SHOW_MAX]:
                self.rel.insert(node, "end", text=x)
        self._say(f"[+] {e}: {total} {word.lower()} over {len(levels)} levels"
                  + ("" if self.shared.get() or self.doc.kind != "site" else " (clocks/enables not followed)"))

    def _is_child(self):
        if not self.elem:
            return self._say("[!] select a hit first.", False)
        q = self.parent_q.get().strip()
        if not q:
            return
        if self.doc.kind == "site" and q not in self.doc.insts and "#" not in q and q not in self.doc.driver:
            hs = self.doc.search(q, whole=True, fields=("inst",)) or self.doc.search(q, fields=("inst",))
            if not hs:
                return self._say(f"[!] no block '{q}'.", False)
            q = hs[0].inst
        p = self.doc.find_path(self.elem, q, depth=max(12, int(self.depth.get() or 1)), shared=self.shared.get())
        self.rel.delete(*self.rel.get_children())
        if not p:
            self.rel.insert("", "end", text=f"{self.elem} is NOT a child of {q} (searched {max(12, self.depth.get())} levels)")
            return self._say(f"[-] {self.elem} is not driven by {q}.", False)
        root = self.rel.insert("", "end", text=f"YES: {self.elem} is a child of {q}, {len(p) - 1} steps", open=True)
        for n, w in p:
            self.rel.insert(root, "end", text=n, values=(f"-> {w}" if w else "",))
        self._say(f"[+] {self.elem} is a child of {q} ({len(p) - 1} steps).")

    def _open_rel(self):
        sel = self.rel.selection()
        if not sel or not self.doc:
            return
        if self.rel.get_children(sel[0]):       # a level / summary row, not an element
            return
        e = self.rel.item(sel[0], "text").split()[0]
        if self.doc.kind == "site":
            name = e.split("#")[0]
            inst = self.doc.insts.get(name)
            if not inst:
                return
            alm = e.split("#b")[1] if "#b" in e else None
            self.hits = [search.Hit("param", name, k, v) for k, v in inst.params.items()
                         if alm is None or not search.ALM_PARAM.search(k) or search.ALM_PARAM.search(k).group(1) == alm]
            self._show_hits(f"{e}: {len(self.hits)} parameters")
        else:
            self.query.set(e)
            self.whole.set(True)
            self._find()
        self._set_elem(e if self.doc.kind != "site" or "#" in e or e in self.doc.insts else e.split("#")[0])


if __name__ == "__main__":
    root = tk.Tk()
    root.withdraw()
    w = SearchWindow(root, sys.argv[1] if len(sys.argv) > 1 else None)
    w.bind("<Destroy>", lambda ev: root.destroy() if ev.widget is w else None)
    root.mainloop()
