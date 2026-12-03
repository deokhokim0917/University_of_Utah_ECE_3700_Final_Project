from pathlib import Path
from html import escape

parts=['<svg xmlns="http://www.w3.org/2000/svg" width="1500" height="1120" viewBox="0 0 1500 1120">','<rect width="1500" height="1120" fill="#f5f7fb"/>']
def text(x,y,s,size=22,weight='normal',color='#1f2937'):
 parts.append(f'<text x="{x}" y="{y}" font-family="Arial,sans-serif" font-size="{size}" font-weight="{weight}" fill="{color}">{escape(s)}</text>')
def box(x,y,w,h,c):
 parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{c}" stroke="#64748b" stroke-width="2"/>')
text(40,48,'DE10-LITE • TWO PLAYER WIRING',34,'bold')
text(40,82,'DIGITAL / ARCADE SWITCH JOYSTICKS ONLY  •  SW9 OFF',20,'bold')
box(460,110,580,840,'#ffffff'); text(495,150,'FPGA — JP1 HEADER (2 × 20)',27,'bold')
pins={1:('P1 UP','#ffe3e3'),2:('P1 DOWN','#ffe3e3'),3:('P1 LEFT','#ffe3e3'),4:('P1 RIGHT','#ffe3e3'),5:('P1 PUNCH','#ffe3e3'),6:('P1 KICK','#ffe3e3'),7:('P1 SPECIAL','#ffe3e3'),8:('MENU','#fff1d3'),9:('UART TX','#fff1d3'),10:('UART RX','#fff1d3'),11:('5V — NO INPUT','#ffc4b8'),12:('GND → 1P','#d7f4dc'),13:('P2 UP','#dceaff'),14:('P2 DOWN','#dceaff'),15:('P2 LEFT','#dceaff'),16:('P2 RIGHT','#dceaff'),17:('P2 PUNCH','#dceaff'),18:('P2 KICK','#dceaff'),19:('P2 SKILL','#dceaff'),20:('P1 SKILL','#ffe3e3'),21:('P2 SPECIAL','#dceaff'),29:('3.3V → 1P','#d7f4dc'),30:('GND → 2P','#d7f4dc')}
for row in range(20):
 for col in range(2):
  n=row*2+col+1; label,color=pins.get(n,('—','#eef1f5')); x=480+col*275; y=170+row*37
  parts.append(f'<rect x="{x}" y="{y}" width="260" height="31" rx="4" fill="{color}" stroke="#94a3b8"/><rect x="{x+4}" y="{y+3}" width="36" height="25" rx="3" fill="#263445"/>')
  text(x+10,y+23,str(n),18,'bold','white'); text(x+48,y+23,label,16,'bold')
box(25,190,410,335,'#fff1f1'); text(50,230,'1P BREADBOARD',27,'bold','#af2731'); text(50,272,'+ rail ← JP1 pin 29 (3.3V)',20,'bold'); text(50,308,'− rail ← JP1 pin 12 (GND)',20,'bold'); text(50,355,'Switch COM → − rail',20); text(50,390,'Switch NO → matching P1 pin',20); text(50,434,'Optional 10k: input → + rail',20); text(50,478,'P1 buttons + joystick switches',19)
box(1065,190,410,335,'#edf4ff'); text(1090,230,'2P BREADBOARD',27,'bold','#1d4ed8'); text(1090,272,'+ rail ← Arduino header 3.3V',19,'bold'); text(1090,308,'− rail ← JP1 pin 30 (GND)',20,'bold'); text(1090,355,'Switch COM → − rail',20); text(1090,390,'Switch NO → matching P2 pin',20); text(1090,434,'Optional 10k: input → + rail',20); text(1090,478,'P2 buttons + joystick switches',19)
box(25,570,410,290,'#ffffff'); text(48,610,'EACH SWITCH',25,'bold'); text(48,650,'NO ─── JP1 input',22); text(48,690,'COM ── GND rail',22); text(48,735,'Input ─ 10k ─ 3.3V rail',20); text(48,775,'Internal weak pull-ups enabled.',18); text(48,815,'Do not connect 5V to input.',19,'bold','#b91c1c')
box(1065,570,410,290,'#ffffff'); text(1090,610,'USB-UART  (3.3V LOGIC)',22,'bold'); text(1090,650,'JP1 9 TX → adapter RX',20); text(1090,690,'JP1 10 RX ← adapter TX',20); text(1090,730,'Adapter GND → FPGA GND',20); text(1090,775,'Adapter VCC: disconnected',19)
text(40,994,'Power rails are separate wires but share the board’s 3.3V supply and common ground.',20,'bold')
text(40,1032,'Confirm pin 1 and Arduino header 3.3V label on the board before connecting.',20)
text(40,1070,'Analog VRx / VRy modules require different inputs and code; do not wire as digital switches.',20,'bold','#b91c1c')
parts.append('</svg>'); Path('docs/two_player_breadboard_wiring.svg').write_text('\n'.join(parts),encoding='utf-8')
