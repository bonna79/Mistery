Mistery v1.2 (macOS / Linux)
============================

Turns a MiSTer Cyclone V core (RBF for the DE10-Nano, device 5CSEBA6U23I7) into source, lets you search
and edit it, and rebuilds a new RBF.

Start
  macOS  double-click Mistery.app. The first time macOS may say it can't check the developer: right-click
         Mistery.app > Open > Open (only once). Command line: Mistery-commandline/mistery-convert
  Linux  ./Mistery  (GUI)   or   ./mistery-convert  (command line). Keep the folder together: the programs
         need _internal/ and mistral-cv/ next to them. Built on Ubuntu 24.04 (glibc 2.39), x86_64.

Using it
  CONVERT        pick one or more RBFs (FILES) or a folder (FOLDER), an output folder, press CONVERT.
  SEARCH / EDIT  open NAME.v, search blocks / types / parameters / values / wires (text or regex);
                 EDIT, DELETE, CLEAR BLOCK, REPLACE IN HITS; PARENTS / CHILDREN chains level by level;
                 IS CHILD OF; LOGIC shows every LUT_MASK as hex, boolean expression and in words.
                 SAVE keeps NAME.v.bak and checks the file still rebuilds.
  REBUILD RBF    pick the edited NAME.v (NAME.sidecar.json next to it), save the new RBF.
  Command line   mistery-convert NAME.rbf [MORE.rbf ... | FOLDER] OUTDIR [--no-rtl] [--no-source] [--no-sim] [--no-verify] [--ir]
                 mistery-convert --rebuild NAME.v NEW.rbf

Output for NAME.rbf
  NAME.v, NAME.sidecar.json   rebuildable source (unchanged, it rebuilds the RBF byte for byte)
  NAME_rtl.v                  synthesisable RTL Verilog
  NAME_sim.v, rbf_prims.v     behavioural simulation model
  NAME.rebuilt.rbf            rebuild check;  NAME.summary.txt  what was produced
