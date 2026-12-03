"""Inspect the live board. Opening this probe starts a NEW session/reset match."""
import argparse
import time
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from common.serial_manager import SerialManager
from common.settings import STATE_NAMES

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--port',required=True)
    ap.add_argument('--seconds',type=float,default=20)
    args=ap.parse_args()
    manager=SerialManager(args.port)
    end=time.monotonic()+args.seconds
    last=-1;count=0
    print('Press physical START; move both joysticks. Do not run a game at the same time.')
    try:
        while time.monotonic()<end:
            manager.poll(time.monotonic());s=manager.snapshot
            if manager.healthy and s.frame!=last:
                count+=1;last=s.frame
                print(f'{STATE_NAMES[s.state]:10} time={s.seconds:02} hp={s.hp1:03}/{s.hp2:03} '
                      f'wins={s.wins1}/{s.wins2} masks={s.mask1:02X}/{s.mask2:02X} '
                      f'round={s.round_id} ack={s.ack}')
            time.sleep(.005)
    finally:manager.close()
    print(f'{count} valid snapshots observed; parser skipped {manager.parser.bad_frames} bytes.')
    if count<100:raise SystemExit('Fewer than 100 snapshots: inspect COM port, wiring and baud rate.')

if __name__=='__main__':main()
