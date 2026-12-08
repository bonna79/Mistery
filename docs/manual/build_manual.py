#!/usr/bin/env python3
"""Mistery user manual, Italian and English, as HTML -> PDF (headless Chrome / Chromium).

Usage: python3 docs/manual/build_manual.py [--chrome PATH]
Output: docs/manual/Mistery-manual-IT.pdf and Mistery-manual-EN.pdf (images from docs/manual/img/).
"""
import html, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION = "v1.2"

CSS = """
@page { size: A4; margin: 0; }
* { box-sizing: border-box; }
html, body { margin: 0; background: #030603; }
body { font-family: 'Inter', 'Helvetica Neue', Arial, sans-serif; color: #c9f5c0; font-size: 10pt; line-height: 1.5;
       -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.page { width: 210mm; height: 297mm; padding: 16mm 17mm 14mm; position: relative; page-break-after: always;
        overflow: hidden; background: #030603; }
.page:last-child { page-break-after: auto; }
.mono, h1, h2, h3, code, pre, .tag, .btn, th { font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace; }
h1 { color: #39ff14; font-size: 21pt; margin: 0 0 2mm; letter-spacing: .5px; }
h2 { color: #39ff14; font-size: 14pt; margin: 0 0 4mm; padding-bottom: 2mm; border-bottom: 1px solid #1d4d1d; }
h2 .n { color: #ff00aa; margin-right: 3mm; }
h3 { color: #00dcff; font-size: 10.5pt; margin: 5mm 0 1.5mm; }
p { margin: 0 0 2.6mm; }
b, strong { color: #ffffff; font-weight: 600; }
code { color: #00dcff; font-size: 8.8pt; background: #07100a; padding: 0 1mm; border-radius: 2px; }
pre { background: #000; border: 1px solid #1d4d1d; border-left: 3px solid #39ff14; color: #39ff14; font-size: 8.4pt;
      padding: 2.5mm 3.5mm; margin: 1.5mm 0 3mm; white-space: pre-wrap; line-height: 1.45; }
pre .c { color: #2f8f2f; }
.btn { display: inline-block; border: 1px solid #39ff14; color: #39ff14; background: #07100a; font-size: 8pt;
       font-weight: 700; padding: .2mm 1.6mm; border-radius: 1px; white-space: nowrap; }
.btn.go { background: #39ff14; color: #030603; }
table { width: 100%; border-collapse: collapse; margin: 1.5mm 0 3mm; font-size: 9pt; }
th { color: #00dcff; text-align: left; font-size: 8.4pt; background: #07100a; border-bottom: 1px solid #1d4d1d;
     padding: 1.6mm 2mm; }
td { padding: 1.5mm 2mm; border-bottom: 1px solid #0f2a0f; vertical-align: top; }
td:first-child { white-space: nowrap; }
.shot { border: 1px solid #1d4d1d; display: block; margin: 2mm auto 1.5mm; max-width: 100%; }
.cap { color: #2f8f2f; font-size: 8pt; text-align: center; margin-bottom: 3mm; font-family: 'JetBrains Mono', monospace; }
.two { display: flex; gap: 5mm; align-items: flex-start; }
.two > div { flex: 1; }
.note { border: 1px solid #1d4d1d; border-left: 3px solid #00dcff; background: #07100a; padding: 2.5mm 3.5mm;
        margin: 2mm 0 3mm; font-size: 9pt; }
.warn { border-left-color: #ff00aa; }
.note .t { color: #00dcff; font-family: 'JetBrains Mono', monospace; font-weight: 700; font-size: 8.4pt; }
.warn .t { color: #ff00aa; }
.foot { position: absolute; bottom: 7mm; left: 17mm; right: 17mm; display: flex; justify-content: space-between;
        font-family: 'JetBrains Mono', monospace; font-size: 7.5pt; color: #2f8f2f; border-top: 1px solid #0f2a0f;
        padding-top: 1.5mm; }
.foot .m { color: #ff00aa; }
ol, ul { margin: 0 0 2.6mm; padding-left: 5.5mm; }
li { margin-bottom: 1mm; }
.step { counter-increment: s; }
/* cover */
.cover { display: flex; flex-direction: column; justify-content: center; align-items: center; text-align: center; }
.banner { color: #39ff14; font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace; font-size: 9.2pt; line-height: 1.05;
          white-space: pre; margin: 6mm 0 4mm; text-align: left; }
.banner span:nth-child(1) { color: #39ff14 } .banner span:nth-child(2) { color: #2cf05a }
.banner span:nth-child(3) { color: #1fe08f } .banner span:nth-child(4) { color: #12d0c0 }
.banner span:nth-child(5) { color: #00dcff } .banner span:nth-child(6) { color: #ff00aa }
.sub { color: #ff00aa; font-family: 'JetBrains Mono', monospace; font-size: 11pt; margin-bottom: 10mm; }
.cover .title { color: #fff; font-size: 24pt; font-weight: 700; margin: 2mm 0; }
.cover .meta { color: #2f8f2f; font-family: 'JetBrains Mono', monospace; font-size: 9pt; margin-top: 14mm; line-height: 1.8; }
.toc { width: 120mm; text-align: left; margin-top: 10mm; font-family: 'JetBrains Mono', monospace; font-size: 9.5pt; }
.toc div { display: flex; justify-content: space-between; border-bottom: 1px dotted #1d4d1d; padding: 1.2mm 0; }
.toc .n { color: #ff00aa; margin-right: 3mm; }
"""

BANNER = [
    "███╗   ███╗██╗███████╗████████╗███████╗██████╗ ██╗   ██╗",
    "████╗ ████║██║██╔════╝╚══██╔══╝██╔════╝██╔══██╗╚██╗ ██╔╝",
    "██╔████╔██║██║███████╗   ██║   █████╗  ██████╔╝ ╚████╔╝ ",
    "██║╚██╔╝██║██║╚════██║   ██║   ██╔══╝  ██╔══██╗  ╚██╔╝  ",
    "██║ ╚═╝ ██║██║███████║   ██║   ███████╗██║  ██║   ██║   ",
    "╚═╝     ╚═╝╚═╝╚══════╝   ╚═╝   ╚══════╝╚═╝  ╚═╝   ╚═╝   ",
]


def b(x, go=False):
    return f'<span class="btn{" go" if go else ""}">{html.escape(x)}</span>'


# ------------------------------------------------------------------------------------------------ content
# Each language: cover strings, TOC titles, then page bodies (HTML). {B:NAME} -> button, {G:NAME} -> green button.

def fmt(s):
    import re
    s = re.sub(r"\{G:([^}]+)\}", lambda m: b(m.group(1), True), s)
    return re.sub(r"\{B:([^}]+)\}", lambda m: b(m.group(1)), s)


IT = {
    "lang": "it", "doc": "Manuale utente", "sub": "-=[ RBF -> SOURCE ]=-   MiSTer FPGA bitstream decompiler",
    "meta": f"versione {VERSION} &nbsp;::&nbsp; macOS · Windows · Linux<br>dispositivo Cyclone V 5CSEBA6U23I7 (DE10-Nano)",
    "toc": ["Cos'è Mistery", "Installazione", "Finestra principale", "I file prodotti", "SEARCH / EDIT: cercare",
            "Modificare e salvare", "Relazioni: genitori e figli", "LOGIC: leggere una LUT", "Esempi pratici",
            "Riga di comando e consigli"],
    "page": "pagina",
}
EN = {
    "lang": "en", "doc": "User manual", "sub": "-=[ RBF -> SOURCE ]=-   MiSTer FPGA bitstream decompiler",
    "meta": f"version {VERSION} &nbsp;::&nbsp; macOS · Windows · Linux<br>device Cyclone V 5CSEBA6U23I7 (DE10-Nano)",
    "toc": ["What Mistery is", "Installation", "Main window", "Output files", "SEARCH / EDIT: searching",
            "Editing and saving", "Relations: parents and children", "LOGIC: reading a LUT", "Worked examples",
            "Command line and tips"],
    "page": "page",
}

IT["pages"] = [
# 1 cos'è
"""
<p><b>Mistery</b> prende un core MiSTer FPGA (file <code>.rbf</code>, il bitstream che il DE10-Nano carica) e lo
trasforma di nuovo in sorgente: un file che puoi leggere, cercare, modificare e <b>ricompilare in un nuovo RBF</b>.</p>
<p>Il percorso tipico è in quattro passi:</p>
<pre><span class="c"> [1] CONVERT </span>  core.rbf  ->  core.v + core.sidecar.json (+ RTL, simulazione)
<span class="c"> [2] SEARCH  </span>  trova blocchi, parametri, valori; vedi chi pilota chi e cosa fa ogni LUT
<span class="c"> [3] EDIT    </span>  cambia i parametri che ti interessano e salva
<span class="c"> [4] REBUILD </span>  core.v  ->  core_mod.rbf, da copiare sulla SD del MiSTer</pre>
<h3>Cosa c'è di nuovo nella v1.2</h3>
<ul>
<li>La finestra {B:SEARCH / EDIT}: ricerca per nome, tipo, parametro, valore o filo, con testo semplice o regex.</li>
<li>Modifica, eliminazione e sostituzione dei parametri, con salvataggio controllato (il file deve restare ricompilabile).</li>
<li>Le catene di dipendenza: <b>genitori</b> (chi pilota un blocco) e <b>figli</b> (chi viene pilotato), livello per livello, con i conteggi.</li>
<li>{B:IS CHILD OF}: dice se un elemento dipende da un altro blocco e mostra il percorso.</li>
<li>Il pannello {B:LOGIC}: ogni <code>LUT_MASK</code> in esadecimale, come espressione booleana e spiegata a parole.</li>
<li>Versioni per macOS (Apple Silicon) e Linux oltre a Windows, con la nuova icona.</li>
</ul>
<div class="note"><span class="t">// A CHI SERVE</span><br>A chi vuole capire o modificare un core: correggere una tabella ROM, cambiare una funzione
logica, studiare come è collegato un segnale. Usalo su core open source e sui tuoi progetti.</div>
<h3>Le parole che userai</h3>
<table>
<tr><th>Termine</th><th>Significato</th></tr>
<tr><td><code>LAB</code> / <code>MLAB</code></td><td>Blocco logico del Cyclone V con 10 ALM. Nel sorgente si chiama per posizione, es. <code>LAB_038_012</code>.</td></tr>
<tr><td>ALM</td><td>Cella logica dentro un LAB: una LUT a 6 ingressi (divisibile in due) e i suoi flip-flop. In Mistery: <code>LAB_038_012#b3</code> = ALM 3.</td></tr>
<tr><td><code>LUT_MASK__n</code></td><td>Tabella di verità a 64 bit dell'ALM <i>n</i>: decide la funzione logica.</td></tr>
<tr><td><code>M10K</code>, <code>DSP</code></td><td>Blocchi di memoria (righe <code>RAM__n</code>) e moltiplicatori.</td></tr>
<tr><td>wire / filo</td><td>Collegamento tra un'uscita e uno o più ingressi, chiamato dal suo driver, es. <code>n_LAB_001_034_5_FFT0</code>.</td></tr>
</table>
""",
# 2 installazione
"""
<h3>macOS (Apple Silicon)</h3>
<ol>
<li>Scarica <code>Mistery-macos-arm64-v1.2.zip</code> dalla pagina Releases del repository e scompattalo.</li>
<li>La prima volta: tasto destro su <b>Mistery.app</b> &gt; <b>Apri</b> &gt; <b>Apri</b>. macOS lo chiede una sola volta, perché l'app non è firmata da uno sviluppatore registrato.</li>
<li>Da quel momento basta il doppio clic. Nello zip c'è anche <code>Mistery-commandline/mistery-convert</code> per il Terminale.</li>
</ol>
<h3>Windows 10 / 11 (64 bit)</h3>
<ol>
<li>Scarica <code>Mistery-windows-x64-v1.2.zip</code>, scompattalo dove vuoi.</li>
<li>Avvia <b>Mistery.exe</b>. Non serve installare niente. Tieni la cartella intera: l'exe ha bisogno di <code>_internal\\</code> e <code>mistral-cv\\</code>.</li>
</ol>
<h3>Linux (x86_64)</h3>
<pre>tar xzf Mistery-linux-x86_64-v1.2.tar.gz
cd Mistery-linux-x86_64-v1.2
./Mistery                 <span class="c"># interfaccia grafica</span>
./mistery-convert --help  <span class="c"># riga di comando</span></pre>
<p>Serve una distribuzione con glibc 2.35 o più recente (Ubuntu 22.04 e successive, Debian 12, Fedora 36…).</p>
<h3>Dai sorgenti (tutti i sistemi)</h3>
<p>Scarica <code>Mistery-src-v1.2.zip</code> e segui <code>INSTALL.txt</code>. In breve:</p>
<table>
<tr><th>Sistema</th><th>Comando</th></tr>
<tr><td>macOS</td><td><code>brew install cmake ninja xz python-tk</code>, poi <code>bash build.sh</code>. Per creare l'app: <code>bash rbf2src/packaging/build_mac.sh</code></td></tr>
<tr><td>Linux</td><td><code>sudo apt install build-essential cmake ninja-build liblzma-dev python3-tk</code>, poi <code>bash build.sh</code></td></tr>
<tr><td>Windows</td><td>Installa MSYS2 e Python 3 (python.org), poi doppio clic su <code>build-windows.bat</code></td></tr>
</table>
<div class="note"><span class="t">// LINGUA</span><br>Le spiegazioni del pannello LOGIC seguono la lingua del sistema (italiano o inglese).
Per sceglierla a mano avvia il programma con la variabile <code>MISTERY_LANG=it</code> oppure <code>MISTERY_LANG=en</code>.</div>
""",
# 3 finestra principale
"""
<img class="shot" src="img/main.png" style="width:128mm">
<div class="cap">la finestra principale di Mistery v1.2</div>
<table>
<tr><th>Comando</th><th>Cosa fa</th></tr>
<tr><td><span class="mono" style="color:#00dcff">[ RBF(s) ]</span></td><td>Il core da convertire. Puoi scrivere più file separati da <code>;</code> oppure una cartella.</td></tr>
<tr><td>{B:FILES}</td><td>Scegli uno o più <code>.rbf</code> (Ctrl/⌘ o Maiusc per selezionarne diversi).</td></tr>
<tr><td>{B:FOLDER}</td><td>Scegli una cartella: vengono convertiti tutti i <code>.rbf</code> che contiene.</td></tr>
<tr><td><span class="mono" style="color:#00dcff">[ OUTPUT ]</span> {B:BROWSE}</td><td>La cartella dove scrivere i risultati. Se è vuota quando scegli i file, viene proposta <code>NOME_source</code> accanto all'RBF (con più file o una cartella: <code>mistery_source</code>).</td></tr>
<tr><td><span class="mono" style="color:#00dcff">PAYLOAD</span></td><td>Cosa produrre: RTL VERILOG, REBUILDABLE SOURCE, SIM MODEL, VERIFY (attivi di default) e NETLIST JSON (spento, file grande).</td></tr>
<tr><td>{G:>> CONVERT <<}</td><td>Avvia la conversione. Con più RBF ognuno va in una sottocartella col suo nome. Il riquadro in basso mostra l'avanzamento.</td></tr>
<tr><td>{B:OPEN OUTPUT}</td><td>Apre la cartella dei risultati nel Finder, in Esplora risorse o nel file manager. Si attiva a conversione finita.</td></tr>
<tr><td>{B:REBUILD RBF}</td><td>Scegli un <code>NOME.v</code> (anche modificato, con <code>NOME.sidecar.json</code> accanto) e il nome del nuovo RBF, proposto come <code>NOME_mod.rbf</code>.</td></tr>
<tr><td>{B:SEARCH / EDIT}</td><td>Apre la finestra di ricerca e modifica. Se nella cartella di output c'è un solo <code>NOME.v</code>, lo apre già.</td></tr>
</table>
<div class="note"><span class="t">// VERIFY</span><br>Con VERIFY attivo Mistery ricompila subito l'RBF dal sorgente e lo confronta byte per byte
con l'originale. Il messaggio <code>rebuild verified byte-identical</code> ti garantisce che il sorgente è completo:
ogni differenza nel tuo RBF modificato verrà solo dalle tue modifiche.</div>
""",
# 4 file prodotti
"""
<p>Per un core <code>NOME.rbf</code> la cartella di output contiene:</p>
<table>
<tr><th>File</th><th>Contenuto</th></tr>
<tr><td><code>NOME.v</code><br><code>NOME.sidecar.json</code></td><td><b>Sorgente ricompilabile.</b> Un'istanza per ogni blocco usato del chip, con la configurazione come parametri; il routing fisico sta nel sidecar. È il file su cui lavora SEARCH / EDIT e quello che legge REBUILD RBF. Tienili sempre insieme.</td></tr>
<tr><td><code>NOME_rtl.v</code></td><td>Verilog RTL sintetizzabile: ogni LUT come equazione booleana, ogni flip-flop come blocco <code>always</code>, le RAM come array con il contenuto.</td></tr>
<tr><td><code>NOME_sim.v</code><br><code>rbf_prims.v</code></td><td>Modello per simulatori (Icarus, Verilator, ModelSim).</td></tr>
<tr><td><code>NOME.rebuilt.rbf</code></td><td>L'RBF ricompilato dal sorgente per la verifica.</td></tr>
<tr><td><code>NOME.ir.json</code></td><td>La netlist completa in JSON (solo se attivi NETLIST JSON).</td></tr>
<tr><td><code>NOME.summary.txt</code></td><td>Riepilogo: hash dell'RBF, file scritti, esito della verifica, blocchi non ancora modellati.</td></tr>
</table>
<h3>Com'è fatto NOME.v</h3>
<pre>  mistral_LAB #(
    .LUT_MASK__3("a555a555.a0005fff"),   <span class="c">// funzione dell'ALM 3</span>
    .TMODE__3("E_0"),                     <span class="c">// modo della metà alta</span>
    .CLK0_SEL("CLKB")                     <span class="c">// impostazione comune del LAB</span>
  )
  LAB_001_005 (
    .A_b3(n_LAB_002_011_5_FFT0),          <span class="c">// ingresso A dell'ALM 3</span>
    .FFT0_b3(n_LAB_001_005_3_FFT0),       <span class="c">// uscita: dà il nome al filo</span>
    ...
  );</pre>
<p>Il suffisso <code>__n</code> di un parametro e <code>_bn</code> di una porta indicano l'ALM <i>n</i> del LAB.
Un parametro senza suffisso vale per tutto il blocco.</p>
<div class="note warn"><span class="t">// COSA SI PUÒ CAMBIARE</span><br>Puoi cambiare o eliminare i <b>parametri</b> (valori tra virgolette).
Non puoi cambiare i <b>collegamenti</b> (fili e porte): servirebbe rifare il routing, e il rebuild li rifiuta.
Eliminare un parametro lo riporta al valore di default del bitstream.</div>
""",
# 5 search
"""
<img class="shot" src="img/search_it.png" style="width:176mm">
<div class="cap">SEARCH / EDIT: risultati a sinistra, relazioni e logica a destra</div>
<h3>Aprire un file</h3>
<p>{B:OPEN} carica un file. Con <code>NOME.v</code> hai tutte le funzioni. Un <code>_rtl.v</code> o <code>_sim.v</code> si apre in <b>modalità testo</b>: ricerca, modifica ed eliminazione per riga, e dipendenze ricavate da <code>assign</code> e <code>&lt;=</code>.</p>
<h3>Cercare</h3>
<p>Scrivi nel campo <span class="mono" style="color:#00dcff">[ SEARCH ]</span> e premi {G:>> FIND <<} o Invio.</p>
<table>
<tr><th>Opzione</th><th>Effetto</th></tr>
<tr><td>REGEX</td><td>Il testo è un'espressione regolare, es. <code>^LUT_MASK__[0-4]$</code>.</td></tr>
<tr><td>MATCH CASE</td><td>Distingue maiuscole e minuscole.</td></tr>
<tr><td>WHOLE WORD</td><td>Solo parole intere: <code>LAB_001_001</code> non trova <code>LAB_001_0010</code>.</td></tr>
<tr><td>in: BLOCK TYPE PARAM VALUE WIRE</td><td>Dove cercare: nome del blocco, tipo (<code>LAB</code>, <code>M10K</code>…), nome del parametro, valore, nome del filo.</td></tr>
</table>
<p>Le colonne dei risultati: <b>KIND</b> (<code>inst</code>, <code>type</code>, <code>param</code>, <code>wire</code> o <code>line</code>), <b>BLOCK</b>, <b>ALM</b>, <b>KEY</b>, <b>VALUE</b> e <b>LOGIC</b>, cioè la funzione della LUT in breve. Vengono mostrati i primi 5.000 risultati, ma il conteggio in alto è sempre quello completo.</p>
""",
# 6 modificare
"""
<table>
<tr><th>Pulsante</th><th>Cosa fa</th></tr>
<tr><td>{B:EDIT}</td><td>Cambia il valore del parametro selezionato (o la riga, in modalità testo). Anche il doppio clic sul risultato apre EDIT. I valori non possono contenere virgolette.</td></tr>
<tr><td>{B:DELETE}</td><td>Elimina i parametri selezionati (puoi selezionarne più di uno). Chiede conferma.</td></tr>
<tr><td>{B:CLEAR BLOCK}</td><td>Elimina <b>tutti</b> i parametri dei blocchi selezionati. I blocchi restano collegati, ma tornano alla configurazione di default.</td></tr>
<tr><td><span class="mono" style="color:#2f8f2f">replace with</span> + {B:REPLACE IN HITS}</td><td>Sostituisce il testo cercato con quello scritto nel campo, nei valori dei risultati selezionati oppure di tutti se non ne selezioni nessuno.</td></tr>
<tr><td>{B:DELETE ALL HITS}</td><td>Elimina tutti i parametri trovati dalla ricerca. Chiede conferma.</td></tr>
<tr><td>{G:SAVE}</td><td>Scrive il file. La versione precedente resta in <code>NOME.v.bak</code>. Se c'è il sidecar, Mistery controlla che il file si possa ricompilare e, in caso contrario, non salva.</td></tr>
<tr><td>{B:SAVE AS}</td><td>Salva con un altro nome (es. <code>core_mod.v</code>) e copia accanto il sidecar, che serve a REBUILD RBF.</td></tr>
</table>
<p>Le modifiche restano in memoria finché non salvi. Se chiudi la finestra con modifiche non salvate, Mistery te lo chiede.</p>
<div class="note"><span class="t">// FLUSSO CONSIGLIATO</span>
<ol style="margin:1mm 0 0">
<li>Converti con VERIFY attivo e controlla che dica <i>byte-identical</i>.</li>
<li>Fai le modifiche e usa {B:SAVE AS} con un nome nuovo, così l'originale resta intatto.</li>
<li>{B:REBUILD RBF} sul file nuovo &gt; <code>core_mod.rbf</code>.</li>
<li>Copia l'RBF sulla SD: i core arcade vanno in <code>_Arcade/cores/</code>, col nome che si aspetta il file MRA.</li>
</ol></div>
<div class="note warn"><span class="t">// ATTENZIONE</span><br>Un RBF modificato male può non avviarsi o comportarsi in modo strano, ma non danneggia
il MiSTer: basta rimettere l'RBF originale. Per i cambi importanti simula prima con <code>NOME_sim.v</code>.</div>
""",
# 7 relazioni
"""
<div class="two">
<div><img class="shot" src="img/children_it.png" style="width:82mm"><div class="cap">▼ CHILDREN, 4 livelli</div></div>
<div><img class="shot" src="img/ischild_it.png" style="width:82mm"><div class="cap">IS CHILD OF: percorso trovato</div></div>
</div>
<p>Quando selezioni un risultato, in alto a destra compare l'elemento (es. <code>LAB_001_005#b3</code>) con il numero di <b>genitori</b> (chi lo pilota) e di <b>figli</b> (chi pilota).</p>
<table>
<tr><th>Comando</th><th>Cosa fa</th></tr>
<tr><td>{B:▲ PARENTS}</td><td>La catena di chi pilota l'elemento. Il livello 1 mostra ogni collegamento con il filo e la porta, i livelli successivi gli elementi con il loro numero.</td></tr>
<tr><td>{B:▼ CHILDREN}</td><td>La catena degli elementi pilotati, con la stessa struttura.</td></tr>
<tr><td>levels</td><td>Quanti livelli seguire (da 1 a 50, default 3). In cima trovi il totale: <i>"PARENTS: 20 in 3 levels"</i>.</td></tr>
<tr><td>follow clocks / enables / clears</td><td>Se spento (consigliato), clock, enable e clear condivisi del LAB compaiono solo al livello 1: arrivano quasi ovunque e renderebbero la catena enorme.</td></tr>
<tr><td>{B:IS CHILD OF} + {B:CHECK}</td><td>Scrivi un blocco (es. <code>LAB_001_014</code>) e premi CHECK o Invio. La risposta è <b>YES</b> con il percorso dal genitore all'elemento, oppure <b>NOT</b>. Cerca fino a 12 livelli, o di più se imposti più livelli.</td></tr>
<tr><td>doppio clic</td><td>Su un elemento dell'albero elenca i suoi parametri. Per un'ALM mostra solo quelli di quell'ALM più quelli comuni del blocco.</td></tr>
</table>
<div class="note"><span class="t">// PER ALM</span><br>I LAB vengono tracciati per singola ALM: <code>LAB_x_y#b3</code> considera solo gli ingressi e le uscite dell'ALM 3,
così le catene restano precise. Un blocco senza <code>#</code> (es. <code>M10K_049_001</code>) è considerato intero.</div>
""",
# 8 logic
"""
<div class="two">
<div style="flex:1.1"><img class="shot" src="img/logic_it.png" style="width:92mm"><div class="cap">pannello LOGIC</div></div>
<div>
<p>Selezionando un risultato <code>LUT_MASK__n</code> (o un'ALM <code>LAB_x_y#bn</code>) il pannello mostra tre cose:</p>
<ol>
<li><b>hex</b>: il valore com'è nel file, es. <code>a555a555.a0005fff</code>, e il modo dell'ALM (<code>TMODE</code>, <code>BMODE</code>).</li>
<li><b>espressione booleana</b> di ogni uscita sugli ingressi reali, già semplificata. <code>~</code> = NOT, <code>&amp;</code> = AND, <code>|</code> = OR.</li>
<li><b>in chiaro</b>: una frase come "copia di D", "NAND di E0, F0", "multiplexer: se A=1 allora B, altrimenti C".</li>
</ol>
</div></div>
<h3>Come leggere il valore</h3>
<p>Il valore ha 64 bit, scritti come due gruppi da 32 separati da un punto. Contiene quattro piccole tabelle da 16 bit,
indirizzate dagli ingressi <code>A</code>, <code>B</code>, <code>C</code>/<code>D</code> e da un quarto ingresso che dipende dal modo. Le due metà dell'ALM
(<b>alta</b>, comb0, e <b>bassa</b>, comb1) possono essere due funzioni separate o una sola funzione a 6 ingressi.
Non serve fare i conti a mano: è quello che il pannello calcola per te, con lo stesso modello dell'ALM che Mistery usa per l'RTL.</p>
<table>
<tr><th>Ingresso</th><th>Da dove arriva</th></tr>
<tr><td><code>A B C D</code></td><td>Ingressi dati dell'ALM.</td></tr>
<tr><td><code>E0 F0</code> / <code>E1 F1</code></td><td>Ingressi della metà alta / bassa.</td></tr>
<tr><td><code>TF</code> / <code>BF</code></td><td>Retroazione dai flip-flop dell'ALM stessa.</td></tr>
</table>
<p>Sotto "ingressi" vedi, per ogni pin usato, il filo collegato e il blocco da cui arriva. I pin non collegati valgono 1,
come nel modello di simulazione. Se l'ALM è un sommatore compaiono gli operandi <code>u</code> e <code>v</code> e la somma con riporto.
Se è una MLAB usata come RAM, il valore è contenuto di memoria e non una funzione.</p>
<h3>Esempi di lettura</h3>
<table>
<tr><th>Espressione</th><th>Significa</th></tr>
<tr><td><code>D</code></td><td>l'uscita copia l'ingresso D</td></tr>
<tr><td><code>~(E0 &amp; F0)</code></td><td>NAND: 0 solo quando E0 e F0 sono entrambi 1</td></tr>
<tr><td><code>(C &amp; ~F0) | (~C &amp; F0)</code></td><td>XOR di C e F0: 1 quando sono diversi</td></tr>
<tr><td><code>0</code> / <code>1</code></td><td>costante: con i pin collegati in questo core l'uscita non cambia mai</td></tr>
</table>
""",
# 9 esempi
"""
<h3>1 · Trovare tutte le ALM che fanno la stessa funzione</h3>
<ol>
<li>Copia un valore dalla colonna VALUE, es. <code>df8fda8a.d855d800</code>.</li>
<li>Nel campo SEARCH incollalo e lascia spuntato solo <b>VALUE</b>, poi premi FIND.</li>
<li>Il conteggio dice quante ALM usano quella tabella, e la colonna BLOCK dice dove si trovano.</li>
</ol>
<h3>2 · Modificare una LUT e ricompilare</h3>
<ol>
<li>Cerca <code>LUT_MASK__3</code>, con WHOLE WORD se vuoi solo quel parametro, e seleziona il blocco che ti interessa.</li>
<li>Guarda il pannello LOGIC per capire cosa fa, poi premi {B:EDIT} e scrivi il nuovo valore. Il pannello si aggiorna subito con la nuova funzione.</li>
<li>{B:SAVE AS} &gt; <code>core_mod.v</code>. Se compare <i>rebuild check ok</i>, il file è valido.</li>
<li>Nella finestra principale: {B:REBUILD RBF} &gt; <code>core_mod.v</code> &gt; <code>core_mod.rbf</code>.</li>
</ol>
<h3>3 · Capire da dove arriva un segnale</h3>
<ol>
<li>Seleziona l'ALM (es. <code>LAB_001_005#b3</code>), imposta <b>levels</b> = 3 e premi {B:▲ PARENTS}.</li>
<li>Il livello 1 elenca i fili che entrano e da quale ALM arrivano. I livelli 2 e 3 risalgono la catena.</li>
<li>Doppio clic su un elemento per vederne i parametri, poi selezionalo e ripeti per continuare a risalire.</li>
</ol>
<h3>4 · Questo elemento è figlio di quel blocco?</h3>
<ol>
<li>Seleziona l'elemento, scrivi il blocco in <b>IS CHILD OF</b> (es. <code>LAB_001_014</code>) e premi {B:CHECK}.</li>
<li><b>YES</b> mostra il percorso: <code>LAB_001_014#b3 → LAB_001_188#b1 → LAB_002_042#b0 → LAB_001_005#b3</code>, con i fili tra un passo e l'altro.</li>
</ol>
<h3>5 · Cambiare una riga di ROM in una M10K</h3>
<ol>
<li>Cerca <code>RAM__12</code> con solo <b>PARAM</b> spuntato e WHOLE WORD: trovi la riga 12 di ogni blocco di memoria, e la colonna BLOCK dice quale (es. <code>M10K_049_001</code>).</li>
<li>Per vedere tutte le righe: cerca con REGEX <code>^RAM__[0-9]+$</code> (solo PARAM). I risultati sono elencati blocco per blocco.</li>
<li>Ogni <code>RAM__n</code> è una riga del blocco. Modificala con {B:EDIT}, poi salva e ricompila come nell'esempio 2.</li>
</ol>
""",
# 10 cli e consigli
"""
<h3>Riga di comando</h3>
<pre><span class="c"># convertire uno o più core (una cartella = tutti i .rbf che contiene)</span>
mistery-convert core.rbf out/
mistery-convert cores/ out/ --no-sim --ir
<span class="c"># ricompilare un sorgente modificato</span>
mistery-convert --rebuild out/core.v core_mod.rbf
<span class="c"># dai sorgenti Python: gli stessi comandi con</span>
python3 rbf2src/convert.py core.rbf out/
<span class="c"># cercare, con logica e catene (genitori 3 livelli, figli 2)</span>
python3 rbf2src/search.py out/core.v LUT_MASK__3 --logic --up 3 --down 2
python3 rbf2src/search.py out/core.v "^RAM__1[0-9]$" --regex</pre>
<p>Opzioni di <code>convert</code>: <code>--no-rtl</code>, <code>--no-source</code>, <code>--no-sim</code>, <code>--no-verify</code>, <code>--ir</code>.
Opzioni di <code>search.py</code>: <code>--regex</code>, <code>--case</code>, <code>--logic</code>, <code>--up N</code>, <code>--down N</code>.</p>
<h3>Consigli</h3>
<ul>
<li>Lavora sempre su una copia (SAVE AS) e tieni l'RBF originale.</li>
<li>Prima di modificare, ricompila senza cambiamenti e controlla che l'RBF sia identico: così sai che tutto funziona.</li>
<li>Usa <code>NOME_rtl.v</code> per capire la logica intorno a un blocco, e <code>NOME_sim.v</code> per simulare prima di provare sul MiSTer.</li>
<li>Se una ricerca dà troppi risultati, restringi i campi (solo PARAM o solo VALUE) o usa WHOLE WORD.</li>
<li>Se una catena di figli o genitori esplode, tieni spento <i>follow clocks / enables / clears</i>.</li>
</ul>
<h3>Limiti attuali</h3>
<ul>
<li>Fili e collegamenti non si possono modificare (servirebbe rifare il routing).</li>
<li>Alcuni blocchi (PLL, interfaccia HPS/DDR, alcune modalità RAM/DSP) non sono ancora modellati in RTL e simulazione: sono elencati in <code>NOME.summary.txt</code>. Il sorgente ricompilabile invece li contiene tutti.</li>
<li>Le modifiche a <code>_rtl.v</code> e <code>_sim.v</code> non entrano nel REBUILD RBF, che legge solo <code>NOME.v</code>.</li>
</ul>
<div class="note"><span class="t">// CREDITI</span><br>Mistery è di Meathax ed è basato su <b>Mistral</b>, la libreria open source per i bitstream Cyclone V di Olivier
Galibert e collaboratori (licenza BSD 3-Clause). Usalo sui tuoi progetti e sui core open source.</div>
""",
]

EN["pages"] = [
"""
<p><b>Mistery</b> takes a MiSTer FPGA core (the <code>.rbf</code> bitstream the DE10-Nano loads) and turns it back into
source: a file you can read, search, edit and <b>rebuild into a new RBF</b>.</p>
<p>The usual workflow has four steps:</p>
<pre><span class="c"> [1] CONVERT </span>  core.rbf  ->  core.v + core.sidecar.json (+ RTL, simulation)
<span class="c"> [2] SEARCH  </span>  find blocks, parameters, values; see who drives what and what each LUT does
<span class="c"> [3] EDIT    </span>  change the parameters you care about and save
<span class="c"> [4] REBUILD </span>  core.v  ->  core_mod.rbf, ready for the MiSTer SD card</pre>
<h3>What's new in v1.2</h3>
<ul>
<li>The {B:SEARCH / EDIT} window: search by name, type, parameter, value or wire, as plain text or regex.</li>
<li>Edit, delete and replace parameters, with a checked save (the file must stay rebuildable).</li>
<li>Dependency chains: <b>parents</b> (what drives a block) and <b>children</b> (what it drives), level by level, with counts.</li>
<li>{B:IS CHILD OF}: tells whether an element depends on another block, and shows the path.</li>
<li>The {B:LOGIC} panel: every <code>LUT_MASK</code> as hex, as a boolean expression and in plain words.</li>
<li>macOS (Apple Silicon) and Linux builds next to Windows, with the new icon.</li>
</ul>
<div class="note"><span class="t">// WHO IT IS FOR</span><br>Anyone who wants to understand or modify a core: fix a ROM table, change a logic
function, study how a signal is wired. Use it on open-source cores and on your own designs.</div>
<h3>Words you will meet</h3>
<table>
<tr><th>Term</th><th>Meaning</th></tr>
<tr><td><code>LAB</code> / <code>MLAB</code></td><td>A Cyclone V logic block with 10 ALMs, named by position in the source, e.g. <code>LAB_038_012</code>.</td></tr>
<tr><td>ALM</td><td>A logic cell inside a LAB: a 6-input LUT (which can be split in two) plus its flip-flops. In Mistery: <code>LAB_038_012#b3</code> = ALM 3.</td></tr>
<tr><td><code>LUT_MASK__n</code></td><td>The 64-bit truth table of ALM <i>n</i>: it sets the logic function.</td></tr>
<tr><td><code>M10K</code>, <code>DSP</code></td><td>Memory blocks (rows <code>RAM__n</code>) and multipliers.</td></tr>
<tr><td>wire</td><td>A connection from one output to one or more inputs, named after its driver, e.g. <code>n_LAB_001_034_5_FFT0</code>.</td></tr>
</table>
""",
"""
<h3>macOS (Apple Silicon)</h3>
<ol>
<li>Download <code>Mistery-macos-arm64-v1.2.zip</code> from the repository's Releases page and unzip it.</li>
<li>The first time: right-click <b>Mistery.app</b> &gt; <b>Open</b> &gt; <b>Open</b>. macOS asks only once, because the app is not signed by a registered developer.</li>
<li>After that a double-click is enough. The zip also has <code>Mistery-commandline/mistery-convert</code> for the Terminal.</li>
</ol>
<h3>Windows 10 / 11 (64-bit)</h3>
<ol>
<li>Download <code>Mistery-windows-x64-v1.2.zip</code> and unzip it anywhere.</li>
<li>Run <b>Mistery.exe</b>. Nothing to install. Keep the folder together: the exe needs <code>_internal\\</code> and <code>mistral-cv\\</code>.</li>
</ol>
<h3>Linux (x86_64)</h3>
<pre>tar xzf Mistery-linux-x86_64-v1.2.tar.gz
cd Mistery-linux-x86_64-v1.2
./Mistery                 <span class="c"># graphical interface</span>
./mistery-convert --help  <span class="c"># command line</span></pre>
<p>Needs glibc 2.35 or newer (Ubuntu 22.04 and later, Debian 12, Fedora 36…).</p>
<h3>From source (any system)</h3>
<p>Download <code>Mistery-src-v1.2.zip</code> and follow <code>INSTALL.txt</code>. In short:</p>
<table>
<tr><th>System</th><th>Command</th></tr>
<tr><td>macOS</td><td><code>brew install cmake ninja xz python-tk</code>, then <code>bash build.sh</code>. To make the app: <code>bash rbf2src/packaging/build_mac.sh</code></td></tr>
<tr><td>Linux</td><td><code>sudo apt install build-essential cmake ninja-build liblzma-dev python3-tk</code>, then <code>bash build.sh</code></td></tr>
<tr><td>Windows</td><td>Install MSYS2 and Python 3 (python.org), then double-click <code>build-windows.bat</code></td></tr>
</table>
<div class="note"><span class="t">// LANGUAGE</span><br>The plain-language texts of the LOGIC panel follow the system language (Italian or English).
To choose it yourself, start the program with <code>MISTERY_LANG=en</code> or <code>MISTERY_LANG=it</code>.</div>
""",
"""
<img class="shot" src="img/main.png" style="width:128mm">
<div class="cap">the Mistery v1.2 main window</div>
<table>
<tr><th>Control</th><th>What it does</th></tr>
<tr><td><span class="mono" style="color:#00dcff">[ RBF(s) ]</span></td><td>The core to convert. You can type several files separated by <code>;</code>, or a folder.</td></tr>
<tr><td>{B:FILES}</td><td>Pick one or more <code>.rbf</code> files (Ctrl/⌘ or Shift to select several).</td></tr>
<tr><td>{B:FOLDER}</td><td>Pick a folder: every <code>.rbf</code> in it is converted.</td></tr>
<tr><td><span class="mono" style="color:#00dcff">[ OUTPUT ]</span> {B:BROWSE}</td><td>The folder for the results. If it's empty when you pick the files, <code>NAME_source</code> next to the RBF is suggested (<code>mistery_source</code> for several files or a folder).</td></tr>
<tr><td><span class="mono" style="color:#00dcff">PAYLOAD</span></td><td>What to produce: RTL VERILOG, REBUILDABLE SOURCE, SIM MODEL, VERIFY (on by default) and NETLIST JSON (off, large file).</td></tr>
<tr><td>{G:>> CONVERT <<}</td><td>Starts the conversion. With several RBFs each one gets its own subfolder. The box below shows the progress.</td></tr>
<tr><td>{B:OPEN OUTPUT}</td><td>Opens the output folder in Finder, Explorer or your file manager. Enabled once a conversion has finished.</td></tr>
<tr><td>{B:REBUILD RBF}</td><td>Pick a <code>NAME.v</code> (edited or not, with <code>NAME.sidecar.json</code> next to it) and a name for the new RBF, suggested as <code>NAME_mod.rbf</code>.</td></tr>
<tr><td>{B:SEARCH / EDIT}</td><td>Opens the search and edit window. If the output folder holds exactly one <code>NAME.v</code>, it is opened right away.</td></tr>
</table>
<div class="note"><span class="t">// VERIFY</span><br>With VERIFY on, Mistery rebuilds the RBF from the source straight away and compares it byte for
byte with the original. <code>rebuild verified byte-identical</code> guarantees the source is complete: any difference in
your modified RBF will come only from your edits.</div>
""",
"""
<p>For a core <code>NAME.rbf</code> the output folder holds:</p>
<table>
<tr><th>File</th><th>Content</th></tr>
<tr><td><code>NAME.v</code><br><code>NAME.sidecar.json</code></td><td><b>Rebuildable source.</b> One instance per used block of the chip, its configuration as parameters; the physical routing is in the sidecar. This is the file SEARCH / EDIT works on and REBUILD RBF reads. Always keep the two together.</td></tr>
<tr><td><code>NAME_rtl.v</code></td><td>Synthesisable RTL Verilog: every LUT as a boolean equation, every flip-flop as an <code>always</code> block, RAMs as arrays with their contents.</td></tr>
<tr><td><code>NAME_sim.v</code><br><code>rbf_prims.v</code></td><td>Model for simulators (Icarus, Verilator, ModelSim).</td></tr>
<tr><td><code>NAME.rebuilt.rbf</code></td><td>The RBF rebuilt from the source for the check.</td></tr>
<tr><td><code>NAME.ir.json</code></td><td>The full netlist as JSON (only with NETLIST JSON on).</td></tr>
<tr><td><code>NAME.summary.txt</code></td><td>Summary: RBF hash, files written, check result, blocks not modelled yet.</td></tr>
</table>
<h3>What NAME.v looks like</h3>
<pre>  mistral_LAB #(
    .LUT_MASK__3("a555a555.a0005fff"),   <span class="c">// function of ALM 3</span>
    .TMODE__3("E_0"),                     <span class="c">// mode of the top half</span>
    .CLK0_SEL("CLKB")                     <span class="c">// setting shared by the LAB</span>
  )
  LAB_001_005 (
    .A_b3(n_LAB_002_011_5_FFT0),          <span class="c">// input A of ALM 3</span>
    .FFT0_b3(n_LAB_001_005_3_FFT0),       <span class="c">// output: names the wire</span>
    ...
  );</pre>
<p>The suffix <code>__n</code> of a parameter and <code>_bn</code> of a port mean ALM <i>n</i> of the LAB.
A parameter without a suffix applies to the whole block.</p>
<div class="note warn"><span class="t">// WHAT YOU CAN CHANGE</span><br>You can change or delete <b>parameters</b> (the quoted values).
You can't change <b>connections</b> (wires and ports): that would need re-routing, and the rebuild refuses it.
Deleting a parameter puts it back to the bitstream default.</div>
""",
"""
<img class="shot" src="img/search_en.png" style="width:176mm">
<div class="cap">SEARCH / EDIT: hits on the left, relations and logic on the right</div>
<h3>Opening a file</h3>
<p>{B:OPEN} loads a file. <code>NAME.v</code> gives you every feature. A <code>_rtl.v</code> or <code>_sim.v</code> opens in <b>text mode</b>: search, edit and delete by line, with dependencies taken from <code>assign</code> and <code>&lt;=</code>.</p>
<h3>Searching</h3>
<p>Type in the <span class="mono" style="color:#00dcff">[ SEARCH ]</span> field and press {G:>> FIND <<} or Enter.</p>
<table>
<tr><th>Option</th><th>Effect</th></tr>
<tr><td>REGEX</td><td>The text is a regular expression, e.g. <code>^LUT_MASK__[0-4]$</code>.</td></tr>
<tr><td>MATCH CASE</td><td>Upper and lower case are different.</td></tr>
<tr><td>WHOLE WORD</td><td>Whole words only: <code>LAB_001_001</code> does not find <code>LAB_001_0010</code>.</td></tr>
<tr><td>in: BLOCK TYPE PARAM VALUE WIRE</td><td>Where to look: block name, type (<code>LAB</code>, <code>M10K</code>…), parameter name, value, wire name.</td></tr>
</table>
<p>Result columns: <b>KIND</b> (<code>inst</code>, <code>type</code>, <code>param</code>, <code>wire</code> or <code>line</code>), <b>BLOCK</b>, <b>ALM</b>, <b>KEY</b>, <b>VALUE</b> and <b>LOGIC</b>, the LUT function in short. The first 5,000 hits are listed, and the count at the top is always the full one.</p>
""",
"""
<table>
<tr><th>Button</th><th>What it does</th></tr>
<tr><td>{B:EDIT}</td><td>Changes the value of the selected parameter (or the line, in text mode). Double-clicking a hit opens EDIT too. Values can't contain quotes.</td></tr>
<tr><td>{B:DELETE}</td><td>Deletes the selected parameters (you can select several). Asks for confirmation.</td></tr>
<tr><td>{B:CLEAR BLOCK}</td><td>Deletes <b>every</b> parameter of the selected blocks. The blocks stay connected, but go back to the default configuration.</td></tr>
<tr><td><span class="mono" style="color:#2f8f2f">replace with</span> + {B:REPLACE IN HITS}</td><td>Replaces the searched text with the text in the field, in the values of the selected hits, or of all hits if none is selected.</td></tr>
<tr><td>{B:DELETE ALL HITS}</td><td>Deletes every parameter the search found. Asks for confirmation.</td></tr>
<tr><td>{G:SAVE}</td><td>Writes the file. The previous version stays in <code>NAME.v.bak</code>. With the sidecar present, Mistery checks the file still rebuilds, and doesn't save if it wouldn't.</td></tr>
<tr><td>{B:SAVE AS}</td><td>Saves under another name (e.g. <code>core_mod.v</code>) and copies the sidecar next to it, which REBUILD RBF needs.</td></tr>
</table>
<p>Changes stay in memory until you save. If you close the window with unsaved changes, Mistery asks first.</p>
<div class="note"><span class="t">// SUGGESTED WORKFLOW</span>
<ol style="margin:1mm 0 0">
<li>Convert with VERIFY on and check it says <i>byte-identical</i>.</li>
<li>Make your edits and use {B:SAVE AS} with a new name, so the original stays untouched.</li>
<li>{B:REBUILD RBF} on the new file &gt; <code>core_mod.rbf</code>.</li>
<li>Copy the RBF to the SD card: arcade cores go in <code>_Arcade/cores/</code>, named the way the MRA expects.</li>
</ol></div>
<div class="note warn"><span class="t">// CAREFUL</span><br>A badly modified RBF may not start or may behave oddly, but it can't harm the MiSTer:
just put the original RBF back. For bigger changes, simulate first with <code>NAME_sim.v</code>.</div>
""",
"""
<div class="two">
<div><img class="shot" src="img/children_en.png" style="width:82mm"><div class="cap">▼ CHILDREN, 4 levels</div></div>
<div><img class="shot" src="img/ischild_en.png" style="width:82mm"><div class="cap">IS CHILD OF: path found</div></div>
</div>
<p>When you select a hit, the top right shows the element (e.g. <code>LAB_001_005#b3</code>) with its number of <b>parents</b> (what drives it) and <b>children</b> (what it drives).</p>
<table>
<tr><th>Control</th><th>What it does</th></tr>
<tr><td>{B:▲ PARENTS}</td><td>The chain of what drives the element. Level 1 lists every link with its wire and port, later levels list the elements with their count.</td></tr>
<tr><td>{B:▼ CHILDREN}</td><td>The chain of driven elements, with the same layout.</td></tr>
<tr><td>levels</td><td>How many levels to follow (1 to 50, default 3). The total is at the top: <i>"PARENTS: 20 in 3 levels"</i>.</td></tr>
<tr><td>follow clocks / enables / clears</td><td>When off (recommended), the LAB's shared clock, enable and clear inputs only appear at level 1: they reach almost everything and would make the chain huge.</td></tr>
<tr><td>{B:IS CHILD OF} + {B:CHECK}</td><td>Type a block (e.g. <code>LAB_001_014</code>) and press CHECK or Enter. The answer is <b>YES</b> with the path from the parent to the element, or <b>NOT</b>. It looks up to 12 levels deep, or more if you set more levels.</td></tr>
<tr><td>double-click</td><td>On an element of the tree, lists its parameters. For an ALM only that ALM's ones plus the block's shared ones.</td></tr>
</table>
<div class="note"><span class="t">// PER ALM</span><br>LABs are traced per ALM: <code>LAB_x_y#b3</code> only follows the inputs and outputs of ALM 3, so chains stay
precise. A block without <code>#</code> (e.g. <code>M10K_049_001</code>) is taken as a whole.</div>
""",
"""
<div class="two">
<div style="flex:1.1"><img class="shot" src="img/logic_en.png" style="width:92mm"><div class="cap">LOGIC panel</div></div>
<div>
<p>Select a <code>LUT_MASK__n</code> hit (or an ALM <code>LAB_x_y#bn</code>) and the panel shows three things:</p>
<ol>
<li><b>hex</b>: the value as in the file, e.g. <code>a555a555.a0005fff</code>, and the ALM mode (<code>TMODE</code>, <code>BMODE</code>).</li>
<li><b>boolean expression</b> of each output over the real inputs, already simplified. <code>~</code> = NOT, <code>&amp;</code> = AND, <code>|</code> = OR.</li>
<li><b>plain words</b>: a sentence such as "copy of D", "NAND of E0, F0", "multiplexer: if A=1 then B, else C".</li>
</ol>
</div></div>
<h3>How to read the value</h3>
<p>The value has 64 bits, written as two groups of 32 separated by a dot. It holds four small 16-bit tables addressed by
inputs <code>A</code>, <code>B</code>, <code>C</code>/<code>D</code> and a fourth input that depends on the mode. The two halves of the ALM (<b>top</b>, comb0, and
<b>bottom</b>, comb1) can be two separate functions or a single 6-input function. You don't need to work it out by hand:
that's what the panel computes, using the same ALM model Mistery uses for the RTL.</p>
<table>
<tr><th>Input</th><th>Where it comes from</th></tr>
<tr><td><code>A B C D</code></td><td>Data inputs of the ALM.</td></tr>
<tr><td><code>E0 F0</code> / <code>E1 F1</code></td><td>Inputs of the top / bottom half.</td></tr>
<tr><td><code>TF</code> / <code>BF</code></td><td>Feedback from the ALM's own flip-flops.</td></tr>
</table>
<p>Under "inputs" you see, for each pin in use, the wire connected to it and the block it comes from. Unconnected pins
read 1, as in the simulation model. If the ALM is an adder you get operands <code>u</code> and <code>v</code> and the sum with carry.
If it's an MLAB used as RAM, the value is memory content, not a function.</p>
<h3>Reading examples</h3>
<table>
<tr><th>Expression</th><th>Meaning</th></tr>
<tr><td><code>D</code></td><td>the output copies input D</td></tr>
<tr><td><code>~(E0 &amp; F0)</code></td><td>NAND: 0 only when E0 and F0 are both 1</td></tr>
<tr><td><code>(C &amp; ~F0) | (~C &amp; F0)</code></td><td>XOR of C and F0: 1 when they differ</td></tr>
<tr><td><code>0</code> / <code>1</code></td><td>constant: with the pins this core connects, the output never changes</td></tr>
</table>
""",
"""
<h3>1 · Find every ALM with the same function</h3>
<ol>
<li>Copy a value from the VALUE column, e.g. <code>df8fda8a.d855d800</code>.</li>
<li>Paste it in SEARCH, leave only <b>VALUE</b> ticked and press FIND.</li>
<li>The count tells how many ALMs use that table, and the BLOCK column tells where they are.</li>
</ol>
<h3>2 · Edit a LUT and rebuild</h3>
<ol>
<li>Search <code>LUT_MASK__3</code> (WHOLE WORD if you only want that parameter) and select the block you care about.</li>
<li>Read the LOGIC panel to see what it does, then press {B:EDIT} and type the new value. The panel updates with the new function right away.</li>
<li>{B:SAVE AS} &gt; <code>core_mod.v</code>. <i>rebuild check ok</i> means the file is valid.</li>
<li>In the main window: {B:REBUILD RBF} &gt; <code>core_mod.v</code> &gt; <code>core_mod.rbf</code>.</li>
</ol>
<h3>3 · Find where a signal comes from</h3>
<ol>
<li>Select the ALM (e.g. <code>LAB_001_005#b3</code>), set <b>levels</b> = 3 and press {B:▲ PARENTS}.</li>
<li>Level 1 lists the incoming wires and the ALM each comes from. Levels 2 and 3 go further up the chain.</li>
<li>Double-click an element to see its parameters, then select it and repeat to keep going up.</li>
</ol>
<h3>4 · Is this element a child of that block?</h3>
<ol>
<li>Select the element, type the block in <b>IS CHILD OF</b> (e.g. <code>LAB_001_014</code>) and press {B:CHECK}.</li>
<li><b>YES</b> shows the path: <code>LAB_001_014#b3 → LAB_001_188#b1 → LAB_002_042#b0 → LAB_001_005#b3</code>, with the wires between the steps.</li>
</ol>
<h3>5 · Change a ROM row in an M10K</h3>
<ol>
<li>Search <code>RAM__12</code> with only <b>PARAM</b> ticked and WHOLE WORD: you get row 12 of every memory block, and the BLOCK column tells which (e.g. <code>M10K_049_001</code>).</li>
<li>To see all rows: search with REGEX <code>^RAM__[0-9]+$</code> (PARAM only). The hits are listed block by block.</li>
<li>Each <code>RAM__n</code> is one row of the block. Change it with {B:EDIT}, then save and rebuild as in example 2.</li>
</ol>
""",
"""
<h3>Command line</h3>
<pre><span class="c"># convert one or more cores (a folder = every .rbf in it)</span>
mistery-convert core.rbf out/
mistery-convert cores/ out/ --no-sim --ir
<span class="c"># rebuild an edited source</span>
mistery-convert --rebuild out/core.v core_mod.rbf
<span class="c"># from the Python sources: the same commands with</span>
python3 rbf2src/convert.py core.rbf out/
<span class="c"># search, with logic and chains (parents 3 levels, children 2)</span>
python3 rbf2src/search.py out/core.v LUT_MASK__3 --logic --up 3 --down 2
python3 rbf2src/search.py out/core.v "^RAM__1[0-9]$" --regex</pre>
<p><code>convert</code> options: <code>--no-rtl</code>, <code>--no-source</code>, <code>--no-sim</code>, <code>--no-verify</code>, <code>--ir</code>.
<code>search.py</code> options: <code>--regex</code>, <code>--case</code>, <code>--logic</code>, <code>--up N</code>, <code>--down N</code>.</p>
<h3>Tips</h3>
<ul>
<li>Always work on a copy (SAVE AS) and keep the original RBF.</li>
<li>Before editing, rebuild without changes and check the RBF is identical: then you know everything works.</li>
<li>Use <code>NAME_rtl.v</code> to understand the logic around a block, and <code>NAME_sim.v</code> to simulate before trying it on the MiSTer.</li>
<li>If a search returns too many hits, narrow the fields (PARAM only or VALUE only) or use WHOLE WORD.</li>
<li>If a chain of parents or children explodes, keep <i>follow clocks / enables / clears</i> off.</li>
</ul>
<h3>Current limits</h3>
<ul>
<li>Wires and connections can't be changed (that would need re-routing).</li>
<li>Some blocks (PLLs, the HPS/DDR interface, some RAM/DSP modes) are not modelled yet in RTL and simulation: they are listed in <code>NAME.summary.txt</code>. The rebuildable source contains all of them.</li>
<li>Edits to <code>_rtl.v</code> and <code>_sim.v</code> don't go into REBUILD RBF, which only reads <code>NAME.v</code>.</li>
</ul>
<div class="note"><span class="t">// CREDITS</span><br>Mistery is by Meathax and is built on <b>Mistral</b>, the open-source Cyclone V bitstream library by Olivier
Galibert and contributors (BSD 3-Clause licence). Use it on your own designs and on open-source cores.</div>
""",
]


def build(L):
    banner = "\n".join(f"<span>{html.escape(l)}</span>" for l in BANNER)
    toc = "".join(f'<div><span><span class="n">{i:02d}</span>{html.escape(t)}</span><span>{i + 1}</span></div>'
                  for i, t in enumerate(L["toc"], 1))
    pages = [f"""<div class="page cover">
<img src="img/icon.png" style="width:34mm">
<div class="banner">{banner}</div>
<div class="sub">{L['sub']}</div>
<div class="title">{L['doc']}</div>
<div class="toc">{toc}</div>
<div class="meta">{L['meta']}</div>
</div>"""]
    for i, (title, body) in enumerate(zip(L["toc"], L["pages"]), 1):
        pages.append(f"""<div class="page">
<h2><span class="n">{i:02d}</span>{html.escape(title)}</h2>
{fmt(body)}
<div class="foot"><span>MISTERY {VERSION} :: {L['doc'].upper()}</span><span class="m">{L['page']} {i + 1}</span></div>
</div>""")
    return f"""<!DOCTYPE html><html lang="{L['lang']}"><head><meta charset="utf-8"><title>Mistery {VERSION} {L['doc']}</title>
<style>{CSS}</style></head><body>{''.join(pages)}</body></html>"""


def main(argv):
    chrome = argv[argv.index("--chrome") + 1] if "--chrome" in argv else next(
        (c for c in ("google-chrome", "chromium", "chromium-browser",
                     "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome") if shutil.which(c) or Path(c).exists()), None)
    if not chrome:
        sys.exit("needs Chrome or Chromium (--chrome PATH)")
    for L, tag in ((IT, "IT"), (EN, "EN")):
        src = HERE / f"manual-{tag}.html"
        src.write_text(build(L), encoding="utf-8")
        out = HERE / f"Mistery-manual-{tag}.pdf"
        subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={out}", src.as_uri()], check=True, capture_output=True)
        print("wrote", out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
