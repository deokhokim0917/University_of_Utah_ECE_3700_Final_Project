from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

root=Path(__file__).resolve().parents[1]
import sys
# Usage: python tools/full_wiring_diagram.py <photo_of_de10_lite_board.png>
src=Path(sys.argv[1]) if len(sys.argv)>1 else root/'docs'/'de10_schematic_p13.png'
im=Image.new('RGB',(1800,1740),'white'); d=ImageDraw.Draw(im)
font='C:/Windows/Fonts/arial.ttf'; bold='C:/Windows/Fonts/arialbd.ttf'
def t(x,y,s,size=24,color='#17212d',heavy=False): d.text((x,y),s,font=ImageFont.truetype(bold if heavy else font,size),fill=color)
def box(x,y,w,h,c): d.rounded_rectangle((x,y,x+w,y+h),radius=12,fill=c,outline='#7d8997',width=2)
t(40,20,'DE10-Lite: TWO PLAYERS + HOME BUTTONS',38,heavy=True)
t(40,68,'DIGITAL ARCADE SWITCH JOYSTICKS  |  SW9 OFF  |  No Arduino board',23)
board=Image.open(src).convert('RGB').crop((218,65,582,545)).resize((437,576))
im.paste(board,(45,155))
t(45,110,'BOARD PHOTO (USB connector at top)',24,heavy=True)
px=45+(296-218)*1.2; py=155+(270-65)*1.2
d.ellipse((px-12,py-12,px+12,py+12),outline='#13a645',width=5)
d.line((px+12,py,505,py),fill='#13a645',width=4)
t(510,int(py)-17,'JP7 pin 4 = 3.3V → 2P',22,'#087437',True)
t(45,754,'Green circle: upper 8-socket JP7, fourth from top.',18)
t(45,781,'Confirm 3.3V marking; adjacent pin is 5V.',18,'#b91c1c',True)
t(790,110,'JP1 GPIO HEADER — physical pin numbers',25,heavy=True)
pins={1:('P1 UP','#ffe4e4'),2:('P1 DOWN','#ffe4e4'),3:('P1 LEFT','#ffe4e4'),4:('P1 RIGHT','#ffe4e4'),5:('P1 PUNCH','#ffe4e4'),6:('P1 KICK','#ffe4e4'),7:('P1 SPECIAL','#ffe4e4'),8:('MENU','#fff0c9'),9:('TX → adapter RX','#fff0c9'),10:('RX ← adapter TX','#fff0c9'),11:('5V — DO NOT USE','#ffd2c5'),12:('GND → 1P','#d8f4df'),13:('P2 UP','#dceaff'),14:('P2 DOWN','#dceaff'),15:('P2 LEFT','#dceaff'),16:('P2 RIGHT','#dceaff'),17:('P2 PUNCH','#dceaff'),18:('P2 KICK','#dceaff'),19:('P2 SKILL','#dceaff'),20:('P1 SKILL','#ffe4e4'),21:('P2 SPECIAL','#dceaff'),29:('3.3V → 1P','#d8f4df'),30:('GND → 2P','#d8f4df')}
pins[22]=('P1 HOME (W11) - NEW','#ffb2be')
pins[23]=('P2 HOME (AB10) - NEW','#9bc6ff')
for row in range(20):
 for col in range(2):
  n=row*2+col+1; label,c=pins.get(n,('—','#f1f3f5')); x=790+col*490; y=150+row*38
  d.rectangle((x,y,x+475,y+34),fill=c,outline='#aab4bf',width=1); d.rectangle((x+4,y+3,x+44,y+30),fill='#263442');t(x+11,y+6,str(n),19,'white',True);t(x+55,y+6,label,19,heavy=True)
t(790,925,'Pin 1 / 2 end at top of table; verify orientation on board.',18)
box(40,855,700,235,'#fff0f0');t(65,875,'1P BREADBOARD',26,'#ad1b2a',True)
t(65,918,'+ rail  ←  JP1 pin 29 (3.3V)',23,heavy=True);t(65,956,'− rail  ←  JP1 pin 12 (GND)',23,heavy=True)
t(65,996,'Joystick/button COM → − rail',21);t(65,1032,'Joystick/button NO → red P1 input above',21)
box(40,1110,700,235,'#ecf4ff');t(65,1130,'2P BREADBOARD',26,'#174db5',True)
t(65,1173,'+ rail  ←  JP7 pin 4 (3.3V)',23,heavy=True);t(65,1211,'− rail  ←  JP1 pin 30 (GND)',23,heavy=True)
t(65,1251,'Joystick/button COM → − rail',21);t(65,1287,'Joystick/button NO → blue P2 input above',21)
box(790,980,970,335,'#f8fafc');t(815,1000,'POWER AND CONTROL CONNECTIONS',26,heavy=True)
t(815,1047,'Both power pins share the board 3.3V supply.',22);t(815,1083,'Each switch input: optional 10k resistor to 3.3V.',22)
t(815,1119,'Quartus enables internal weak pull-ups.',22);t(815,1155,'USB-UART: 3.3V logic and common GND.',22)
t(815,1191,'JP1 pin 11 is 5V. Never connect 5V to GPIO.',22,'#b91c1c',True)
t(815,1232,'JP7 pin 4 is 3.3V; verify the 3.3V label.',22,'#b91c1c',True)
box(40,1370,1720,225,'#f8fafc')
t(65,1385,'NEW HOME BUTTONS: press either button to return to the game menu',27,heavy=True)
t(65,1430,'1P: JP1 pin 22 (W11)  ----  HOME switch NO / COM  ----  1P GND rail (JP1 12)',25,'#ad1b2a',True)
t(65,1475,'2P: JP1 pin 23 (AB10) ----  HOME switch NO / COM  ----  2P GND rail (JP1 30)',25,'#174db5',True)
t(65,1520,'Use normally-open contacts: released = open; pressed = connected to GND.',23)
t(65,1555,'Internal pull-ups are already enabled. Recompile and program the updated FPGA design.',23)
t(40,1620,'Digital switch joystick wiring. Analog VRx / VRy modules require different inputs and code.',22,'#b91c1c',True)
t(40,1660,'Source: current arcade_top.v + utah_arcade.qsf; Terasic DE10-Lite schematic / manual.',21)
t(40,1695,'JP1 numbers are connector positions, not FPGA package pin names. Connect with power off.',21)
im.save(root/'docs'/'two_player_full_wiring.png')
