"""Build the complete bundle and two self-contained game distributions."""
from pathlib import Path
import argparse
import zipfile

ROOT=Path(__file__).resolve().parents[1]

def source_files():
    excluded={'.venv','__pycache__','build','db','incremental_db','output_files','work','previews'}
    return [p for p in sorted(ROOT.rglob('*')) if p.is_file()
            and not any(part in excluded for part in p.relative_to(ROOT).parts)
            and p.suffix not in ('.pyc','.vcd','.zip','.wlf')]

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output',type=Path,default=ROOT.parent/'release')
    args=ap.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    files=source_files()
    bundles=[('Utah_Arcade_Complete',None),('Utah_Arcade_Fighter','game1'),('Utah_Pocket_Fighter','game2')]
    for name,game in bundles:
        path=args.output/(name+'.zip')
        with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
            for p in files:
                rel=p.relative_to(ROOT)
                if game:
                    other='game2' if game=='game1' else 'game1'
                    if rel.parts[0]==other or p.name==('run_pocket_fighter.bat' if game=='game1' else 'run_arcade_fighter.bat'):
                        continue
                    if rel.as_posix()=='tools/build_release.py':continue
                    if rel.as_posix()=='README.md':rel=Path('README_full_project.md')
                z.write(p,str(Path(name)/rel))
            if game:
                title='Utah Arcade Fighter' if game=='game1' else 'Utah Pocket Fighter'
                z.writestr(name+'/main.py',f'from common.app import run\nfrom {game}.renderer import Renderer\n\nif __name__ == "__main__":\n    run(Renderer, {title!r})\n')
                readme=f'''# {title}

This is the standalone {title} distribution. It contains the complete game,
shared engine, FPGA project, tests, wiring/protocol notes and licenses.
The other game is available separately or in Utah_Arcade_Complete.zip.

Use Python 3.12 on Windows. From this extracted folder:

```powershell
py -3.12 -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt
.\\.venv\\Scripts\\python.exe main.py
```

Press Enter to start. P1: A/D movement, W jump, F/G punch/kick, H or S block.
The SUMMIT opponent is controlled by the computer; no second player or controller is required.
R resets, F1 shows hitboxes, Escape exits.

After compiling/programming the included FPGA project and wiring a verified
3.3 V USB-UART adapter, substitute your adapter COM port:

```powershell
.\\.venv\\Scripts\\python.exe main.py --mode fpga --port COM5
```

Use physical START/KEY1 to start rounds in FPGA mode. MENU resets the match.
Read `docs/04_wiring.md` before connecting anything. Arduino is not required.

46 core Python tests passed. Pygame rendering, real serial, HDL simulation,
Quartus compilation/timing and physical hardware were not verified in the
creation environment. The fighting-game reference ZIP and instructor rubric
were not supplied; this is a new implementation with original art, not a port
of that missing ZIP. See `docs/01_analysis.md` and `docs/05_testing.md`.

Run tests: `py -m unittest discover -s tests -v` and `py tools/run_hdl_tests.py`.
Renderer smoke test: `.\\.venv\\Scripts\\python.exe main.py --smoke 360 --demo --mute`.
`README_full_project.md` preserves the full combined-release instructions;
commands for the other edition do not apply to this standalone folder.
'''
                z.writestr(name+'/README.md',readme)
        with zipfile.ZipFile(path) as z:
            assert z.testzip() is None
            print(f'{path.name}: {len(z.namelist())} files, {path.stat().st_size} bytes')

if __name__=='__main__':main()
