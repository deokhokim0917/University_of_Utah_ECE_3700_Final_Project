"""Run in any OS with Icarus Verilog on PATH. Fail on any FAIL or missing PASS."""
from pathlib import Path
import shutil
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from common.protocol import Snapshot

def main():
    if not shutil.which('iverilog') or not shutil.which('vvp'):
        raise SystemExit('Install Icarus Verilog and add iverilog/vvp to PATH; no HDL simulation was run.')
    build=ROOT/'fpga'/'build';build.mkdir(exist_ok=True)
    rtl=[str(p) for p in sorted((ROOT/'fpga'/'rtl').glob('*.v'))]
    for name in ['tb_match','tb_link','tb_io','tb_system','tb_tetris_stopwatch']:
        target=build/(name+'.vvp')
        result=subprocess.run(['iverilog','-g2005','-Wall','-s',name,'-o',str(target),
                               str(ROOT/'fpga'/'tb'/(name+'.v')),*rtl],text=True,capture_output=True)
        if result.returncode:
            print(result.stdout+result.stderr);raise SystemExit(result.returncode)
        result=subprocess.run(['vvp',str(target)],cwd=build,text=True,capture_output=True,timeout=60)
        log=result.stdout+result.stderr
        (build/(name+'.log')).write_text(log)
        if result.returncode or 'FAIL:' in log or 'PASS:' not in log:
            print(log);raise SystemExit(1)
        for line in log.splitlines():
            if line.startswith('FRAME '):Snapshot.decode(bytes.fromhex(line[6:]))
            elif line.startswith('PASS:'):print(line)
    print('PASS: every captured hardware status frame decoded by the real Python parser')

if __name__=='__main__':main()
