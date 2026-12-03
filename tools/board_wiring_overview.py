from pathlib import Path
from html import escape
parts=['<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1180" viewBox="0 0 1600 1180">','<rect width="1600" height="1180" fill="#f5f7fb"/>']
def rect(x,y,w,h,fill,stroke='#8190a0',r=8): parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
def txt(x,y,s,size=20,color='#17212d',bold=False): parts.append(f'<text x="{x}" y="{y}" font-family="Arial,sans-serif" font-size="{size}" fill="{color}" font-weight="{"bold" if bold else "normal"}">{escape(s)}</text>')
def line(x1,y1,x2,y2,c): parts.append(f'<path d="M{x1} {y1} L{x2} {y2}" stroke="{c}" stroke-width="5" fill="none"/>')
txt(45,52,'DE10-LITE — 1P + 2P DIRECT FPGA WIRING',34,bold=True)
txt(45,86,'CONCEPTUAL BOARD VIEW — identify connectors and pin 1 on your actual board',19)
rect(370,135,850,920,'#d3ecdf','#236547',20);txt(400,181,'DE10-LITE FPGA BOARD',29,'#18583b',True)
rect(430,270,175,280,'#f9fafb');txt(442,303,'POWER',21,bold=True);txt(442,331,'EXPANSION',17,bold=True)
rect(455,365,125,55,'#b9e8cc');txt(467,399,'3.3V',24,bold=True)
txt(441,468,'Use the socket',15);txt(441,490,'marked 3.3V',15);txt(441,515,'not 5V / RESET',15,'#b91c1c',True)
rect(660,270,175,205,'#2a3544');txt(681,351,'MAX 10',26,'white',True);txt(687,383,'FPGA',24,'white',True)
txt(871,228,'JP1  —  PIN 1 / 2 END',17,bold=True)
pins={1:('P1 UP','#ffe3e3'),2:('P1 DOWN','#ffe3e3'),3:('P1 LEFT','#ffe3e3'),4:('P1 RIGHT','#ffe3e3'),5:('P1 PUNCH','#ffe3e3'),6:('P1 KICK','#ffe3e3'),7:('P1 SPECIAL','#ffe3e3'),8:('MENU','#fff1d3'),9:('UART TX','#fff1d3'),10:('UART RX','#fff1d3'),11:('5V !','#ffc4b8'),12:('GND → 1P','#d7f4dc'),13:('P2 UP','#dceaff'),14:('P2 DOWN','#dceaff'),15:('P2 LEFT','#dceaff'),16:('P2 RIGHT','#dceaff'),17:('P2 PUNCH','#dceaff'),18:('P2 KICK','#dceaff'),19:('P2 SKILL','#dceaff'),20:('P1 SKILL','#ffe3e3'),21:('P2 SPECIAL','#dceaff'),29:('3.3V → 1P','#d7f4dc'),30:('GND → 2P','#d7f4dc')}
for row in range(20):
 for col in range(2):
  n=row*2+col+1; label,c=pins.get(n,('—','#e9eef2'));x=860+col*165;y=245+row*37
  rect(x,y,157,31,c,'#8190a0',3);txt(x+7,y+22,f'{n:02}  {label}',14,bold=True)
rect(30,260,300,300,'#fff0f0');txt(55,303,'1P BREADBOARD',23,'#b42332',True);txt(55,345,'+ ← JP1 29 (3.3V)',19,bold=True);txt(55,380,'− ← JP1 12 (GND)',19,bold=True);txt(55,425,'Switch COM → − rail',18);txt(55,459,'Switch NO → P1 input',18);txt(55,508,'Joystick + 4 buttons',18)
rect(1255,260,315,300,'#edf3ff');txt(1280,303,'2P BREADBOARD',23,'#1d4ed8',True);txt(1280,345,'+ ← board 3.3V socket',18,bold=True);txt(1280,380,'− ← JP1 30 (GND)',19,bold=True);txt(1280,425,'Switch COM → − rail',18);txt(1280,459,'Switch NO → P2 input',18);txt(1280,508,'Joystick + 4 buttons',18)
txt(50,633,'1P: red JP1 cells',19,'#b42332',True);txt(50,672,'2P: blue JP1 cells',19,'#1d4ed8',True);txt(50,711,'SW9 = OFF',20,bold=True);txt(50,750,'10k pull-up to 3.3V',17);txt(50,776,'per input (optional)',17);txt(50,802,'Internal pull-ups enabled',17)
txt(1255,633,'UART adapter, 3.3V logic:',18,bold=True);txt(1255,670,'JP1 9 TX → adapter RX',18);txt(1255,708,'JP1 10 RX ← adapter TX',18);txt(1255,746,'Adapter GND → FPGA GND',18);txt(1255,784,'Adapter VCC unconnected',18)
txt(42,1095,'SWITCH JOYSTICK ONLY — analog VRx / VRy modules need different inputs and code.',20,'#b91c1c',True)
txt(42,1132,'Diagram is schematic; physical header location and orientation must be confirmed on your board.',19)
parts.append('</svg>');Path('docs/fpga_two_player_board_wiring.svg').write_text('\n'.join(parts),encoding='utf-8')
