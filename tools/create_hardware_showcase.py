from pathlib import Path
from xml.sax.saxutils import escape
import re
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle, Preformatted, Image

R=Path(__file__).resolve().parents[1]; out=R/'docs/presentation/Utah_Arcade_하드웨어_쇼케이스.pdf'
pdfmetrics.registerFont(TTFont('KR','C:/Windows/Fonts/malgun.ttf'));pdfmetrics.registerFont(TTFont('KB','C:/Windows/Fonts/malgunbd.ttf'))
pdfmetrics.registerFont(TTFont('Mono','C:/Windows/Fonts/consola.ttf'))
s=getSampleStyleSheet();s.add(ParagraphStyle(name='KTitle',fontName='KB',fontSize=21,leading=30,textColor=colors.HexColor('#17385b'),spaceAfter=12));s.add(ParagraphStyle(name='KH',fontName='KB',fontSize=14,leading=20,textColor=colors.HexColor('#17385b'),spaceBefore=12,spaceAfter=7));s.add(ParagraphStyle(name='KSub',fontName='KB',fontSize=10,leading=15,textColor=colors.HexColor('#a41e35'),spaceBefore=7,spaceAfter=3));s.add(ParagraphStyle(name='KBody',fontName='KR',fontSize=9,leading=15,wordWrap='CJK',spaceAfter=7));s.add(ParagraphStyle(name='KCode',fontName='Mono',fontSize=7,leading=9,backColor=colors.HexColor('#eff3f7'),leftIndent=7,rightIndent=4,spaceBefore=4,spaceAfter=6));s.add(ParagraphStyle(name='KSpeech',fontName='KR',fontSize=9.2,leading=15,leftIndent=8,rightIndent=8,borderPadding=7,backColor=colors.HexColor('#edf5fb'),spaceAfter=6,wordWrap='CJK'))
story=[]
def p(t,sty='KBody'):story.append(Paragraph(escape(t).replace('\n','<br/>'),s[sty]))
def h(t):p(t,'KH')
def sub(t):p(t,'KSub')
def page():story.append(PageBreak())
def tbl(rows,widths):
    t=Table([[Paragraph(escape(str(c)),s['KBody']) for c in row] for row in rows],colWidths=widths,repeatRows=1,hAlign='LEFT');t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#dce9f4')),('GRID',(0,0),(-1,-1),.3,colors.HexColor('#aebdcb')),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),5)]));story.append(t)
def excerpt(path,start,end,explain):
    lines=(R/path).read_text(encoding='utf-8').splitlines();p(f'{path}  |  {start}-{min(end,len(lines))}행','KSub')
    p(explain); code='\n'.join(f'{i:>3}  {lines[i-1]}' for i in range(start,min(end,len(lines))+1));story.append(Preformatted(code,s['KCode'],maxLineLength=105,splitChars=' '))

p('Utah Arcade\nFPGA 하드웨어와 쇼케이스 발표','KTitle')
p('DE10-Lite | 2인 직접 입력 | Tetris + ECE SHOWDOWN | English script + 한국어 해설')
p('현재 작업 폴더와 Quartus QSF에 지정된 소스를 기준으로 작성. 줄 번호는 파일이 바뀌면 달라집니다. 배선과 FPGA 다운로드 및 실제 보드 동작은 이 문서 작성 과정에서 검증하지 않았습니다.')
h('1. 시스템 전체 구조')
p('1P와 2P의 디지털 스위치가 하나의 DE10-Lite에 직접 연결됩니다. 각 빵판은 스위치의 공통 GND와 필요할 경우 3.3V 배선을 정리합니다. FPGA의 UART는 별도 3.3V USB-UART 컨버터를 통해 PC에 연결됩니다. DE10-Lite의 USB-Blaster 프로그래밍 포트와 게임용 UART 연결은 서로 다른 역할입니다.')
flow=[['방향','데이터 이동'],['입력 → 화면','조이스틱/버튼 → JP1 → 동기화·디바운스 → P1/P2 상태 → FPGA TX → USB-UART → PC 입력 처리 → 게임 화면'],['화면 → FPGA','PC 충돌 판정 / 게임 모드 → USB-UART TX → FPGA RX → 명령·CRC 확인 → 세션/라운드 검증 → 게임 상태 갱신'],['FPGA 출력','상태 패킷 → PC / 시간 → 보드 7세그먼트 / 상태 → LED']];tbl(flow,[35*mm,135*mm])
p('FPGA가 모든 게임 화면과 충돌을 계산하는 것은 아닙니다. PC가 게임 로직과 충돌을 처리하고, 격투 모드에서 적중 명령을 보내면 FPGA가 검증 후 체력과 라운드 상태를 관리합니다. 테트리스의 게임 보드는 PC에서 처리하며 FPGA는 입력과 플레이 시간 표시를 지원합니다.')
h('코드와 문서가 다른 부분')
p('docs/WIRING.md의 KEY0 reset 설명은 현재 arcade_top.v와 다릅니다. 현재 KEY0는 HOME 두 개와 함께 BACK 신호입니다. 문서에서 기존 P1 action 3을 BLOCK이라 부르는 부분은 현재 주석의 SKILL과 다를 수 있으므로 버튼 기능은 실행 모드와 PC 입력 설정을 확인하세요. 현재 7세그먼트는 시간만 표시합니다. P2는 --p2-port가 지정되면 별도 Arduino 경로를 사용할 수 있으나, 여기서는 그 옵션을 사용하지 않는 FPGA 직접 연결을 설명합니다.')
page();h('2. JP1 배선 및 전원')
rows=[['기능','1P JP1 / 칩','2P JP1 / 칩'],['위','1 / V10','13 / W5'],['아래','2 / W10','14 / AA15'],['왼쪽','3 / V9','15 / AA14'],['오른쪽','4 / W9','16 / W13'],['동작 1','5 / V8','17 / W12'],['동작 2','6 / W8','18 / AB13'],['동작 3','20 / Y11','19 / AB12'],['동작 4','7 / V7','21 / AB11'],['HOME','22 / W11','23 / AB10']];tbl(rows,[57*mm,56*mm,57*mm])
p('JP1 숫자는 보드 커넥터의 실제 위치이며 V10, W11 같은 이름은 FPGA 패키지 핀입니다. QSF는 패키지 핀을 지정하고, JP1 번호는 보드 회로도/매뉴얼과 대응합니다. 1P 입력은 SW9 OFF일 때 외부 JP1을 사용합니다. SW9 ON이면 P1의 일부가 보드 스위치 테스트 입력으로 대체됩니다.')
p('1P 빵판: JP1 29번 3.3V → + 레일, JP1 12번 GND → - 레일. 2P 빵판: JP7 4번 3.3V → + 레일, JP1 30번 GND → - 레일. JP7은 Arduino 호환 헤더라는 이름이지만 별도 Arduino 보드는 사용하지 않습니다. 3.3V와 인접 5V는 보드 표기 및 회로도로 확인합니다.')
p('각 디지털 스위치의 COM은 해당 GND 레일, NO는 위의 입력 핀에 연결합니다. 눌렀을 때 0인 active-low 방식이며 QSF는 weak pull-up을 설정합니다. JP1 8번 MENU는 선택적인 경기 초기화 입력이고 비워둘 수 있습니다. JP1 11번은 5V입니다. 아날로그 VRx/VRy 모듈은 이 디지털 입력 코드에 그대로 사용할 수 없습니다.')
p('UART 교차 연결: FPGA TX JP1 9/W6 → 컨버터 RXD, 컨버터 TXD → FPGA RX JP1 10/V5, 컨버터 GND → 공통 GND. 컨버터 송신 신호는 3.3V 로직이어야 합니다. 보드가 별도 전원으로 동작하면 컨버터 VCC는 연결하지 않습니다. 전원을 끄고 배선하세요.')
img=R/'docs/two_player_full_wiring.png'
if img.exists():story.append(Image(str(img),width=115*mm,height=115*mm*1740/1800))
page();h('3. 버튼 하나가 화면에 도달하는 과정')
p('① 버튼을 누르면 COM-GND와 NO 입력이 연결되어 해당 JP1 입력이 0이 됩니다. ② arcade_top은 SW9로 외부 입력을 선택하고 P1/P2 비트를 arcade_system에 보냅니다. ③ arcade_input은 각 비트에 debounce를 배치합니다. 두 플립플롭이 비동기 입력을 동기화한 뒤 안정된 시간만큼 유지된 변화만 pressed=1로 반영합니다. ④ arcade_system은 입력 마스크와 일부 짧은 입력의 edge counter를 상태 payload에 넣습니다. ⑤ status_tx 및 uart_tx가 직렬로 전송하고, PC의 common/protocol.py와 serial_manager가 패킷을 읽습니다. ⑥ PC input_manager 및 각 게임의 입력 처리가 캐릭터 행동이나 테트리스 조작으로 변환합니다.')
p('250,000클럭 / 50 MHz = 약 5 ms 디바운스입니다. 보고 요청은 약 100 Hz이므로 상태가 매 프레임 즉시 전송되는 것은 아닙니다. 일부 버튼에는 edge counter가 있어 짧은 탭을 보존하도록 설계했습니다.')
excerpt('fpga/rtl/arcade_top.v',18,31,'SW9 선택은 조합 MUX입니다. back_any_n은 active-low 세 입력을 AND하므로 어느 하나라도 0이면 BACK이 됩니다. P1과 P2는 별도 8비트 입력으로 결합됩니다.')
excerpt('fpga/rtl/debounce.v',12,27,'posedge에서 sync_a와 sync_b를 갱신하고 카운터로 안정 시간을 측정합니다. <=는 클럭에서 저장되는 상태를 표현합니다. reset_n은 active-low 비동기 리셋입니다.')
page();h('4. 조합 논리와 순차 논리')
p('조합 논리: 현재 입력과 저장된 상태를 이용해 결과를 계산합니다. 예: SW9의 삼항 선택, HOME AND, health 0 비교, seven_segment의 case 디코더. 그 자체로 이전 값을 기억하지 않습니다. 순차 논리: 클럭 엣지에서 플립플롭이 상태를 기억합니다. 예: sync_a/sync_b, debounce count, 타이머 seconds, match_engine state와 winner. 조합 조건이 다음 동작을 결정하고 순차 회로가 클럭에서 그 결과를 저장합니다.')
excerpt('fpga/rtl/match_engine.v',19,27,'begin_round와 end_round는 상태 및 입력을 비교해 만드는 조합 신호입니다. phase는 순차 회로이고 second_tick은 phase 비교 결과입니다.')
excerpt('fpga/rtl/match_engine.v',49,68,'reset/clear/begin_round의 우선순위에 따라 state와 round_id를 저장합니다. 라운드는 FPGA에서 즉시 FIGHT로 시작하며 3초 카운트다운은 PC 연출입니다.')
excerpt('fpga/rtl/seven_segment.v',1,19,'숫자에 따라 7개 세그먼트 패턴을 계산하는 조합 디코더입니다. 보드의 LED 출력은 active-low입니다.')
page();h('5. FPGA ↔ PC UART 통신')
p('TX는 보내는 선, RX는 받는 선이므로 서로 교차합니다. 기본값은 115200 baud, UART 8N1입니다. 50 MHz / 115200은 약 434클럭/비트입니다. 전송은 양방향이지만 같은 전선 하나를 공유하는 것이 아니라 TX와 RX를 별도로 씁니다.')
p('FPGA → PC: 27바이트 payload와 CRC 1바이트 = 28바이트 상태 패킷. 플레이어 입력 마스크, 일부 edge counter, 연결, BACK, 세션, 라운드, 시간, 체력 및 승수 등을 포함합니다. PC → FPGA: 13바이트 명령 패킷. HELLO(1)는 세션/모드, HEARTBEAT(2)는 연결 유지 및 테트리스 실행 상태, HITS(3)는 충돌 결과, START_ROUND(4)는 격투 라운드 시작에 사용됩니다. CRC-8은 전송 오류 검출에 쓰이며 link_control은 세션·순서·라운드를 검증합니다.')
excerpt('common/protocol.py',6,22,'PC와 FPGA가 공유하는 프레임 길이 및 CRC-8/ATM 정의입니다. 명령 인수의 의미는 opcode와 모드에 따라 달라집니다.')
excerpt('fpga/rtl/arcade_system.v',98,105,'PC가 시작 명령을 보내면 유효 세션, 라운드와 격투 모드 조건이 맞을 때만 엔진이 시작합니다.')
excerpt('fpga/rtl/arcade_system.v',117,126,'모드에 맞는 상태 필드를 선택하고 입력, 카운터, BACK 및 연결 상태를 payload에 결합합니다.')
page();h('6. Quartus 프로젝트의 Verilog 파일별 해설')
p('아래 목록은 utah_arcade.qsf의 VERILOG_FILE 항목에서 읽었습니다. 각 코드 예시는 현재 파일의 실제 줄이며, 2~4개 핵심 구절과 함께 파일의 입출력과 존재 이유를 설명합니다. UART와 패킷 코드는 AI 도움을 받았다고 발표하세요.')
descs={
'arcade_top':'최상위 외부 핀 경계. 입력은 클럭/스위치/버튼/UART RX, 출력은 UART TX/LED/HEX. 입력 선택과 두 HOME의 공통 BACK을 arcade_system에 연결.',
'arcade_system':'입력 필터, UART, 게임 엔진과 표시를 묶는 중심. 입력 마스크·명령을 받고 상태 패킷과 LED/HEX를 만듦.',
'arcade_input':'8비트 active-low 입력을 받아 각 비트에 debounce를 하나씩 인스턴스화. P1/P2가 각각 사용.',
'debounce':'비동기 스위치를 두 단계로 동기화하고 안정된 변화만 active-high pressed로 출력. 5 ms 설정은 상위 파라미터 기준.',
'game_timer':'round_start에서 시간 초기화, fight_active와 tick_1hz에서 초 감소, 0이면 timeout.',
'health_system':'공격 유효 신호와 피해를 받아 P1/P2 체력을 저장하고 0이면 KO를 출력. 라운드 시작은 체력 초기화.',
'scoreboard':'라운드 종료 때 체력 비교로 승수 갱신하고 경기 종료 여부를 출력.',
'match_engine':'READY/FIGHT/ROUND_OVER/GAME_OVER 상태, 라운드 ID, winner를 관리하고 timer·health·scoreboard를 묶음.',
'tetris_stopwatch':'run과 clear를 받아 50 MHz를 분주하여 테트리스 플레이 분·초를 유지.',
'seven_segment':'4비트 값을 7세그먼트 active-low 패턴으로 변환하는 조합 디코더.',
'uart_rx':'직렬 RX를 동기화하고 start/data/stop을 수신하여 byte와 valid를 출력.',
'uart_tx':'byte와 start를 받아 UART 직렬 비트를 송신하고 busy/done을 표시.',
'command_rx':'UART 바이트 스트림의 헤더와 CRC를 검사하여 opcode/session/sequence/round/인수를 출력.',
'status_tx':'27바이트 payload를 스냅샷으로 저장하고 바이트별 UART 전송 후 CRC를 추가.',
'link_control':'HELLO·HEARTBEAT 세션과 watchdog을 관리하고 유효한 순서/라운드의 HIT만 허용.'}
qsf=(R/'fpga/quartus/utah_arcade.qsf').read_text(); paths=re.findall(r'^set_global_assignment -name VERILOG_FILE\s+\.\./rtl/(\S+)',qsf,re.M)
for fn in paths:
    path='fpga/rtl/'+fn; lines=(R/path).read_text().splitlines();name=Path(fn).stem
    page();h(name+'.v');p(descs.get(name,'QSF에서 참조한 모듈.'))
    p('실제 코드와 줄 번호를 함께 보면서 입력·출력과 제어 흐름을 설명하세요. 아래 발췌는 파일 전체가 아니라 핵심 부분입니다.')
    triggers=['module ','always @','assign ','case(', 'case (','wire begin_round','debounce #','uart_tx #','uart_rx #']
    indexes=[]
    for term in triggers:
        found=next((i+1 for i,line in enumerate(lines) if term in line),None)
        if found and all(abs(found-x)>4 for x in indexes):indexes.append(found)
    for start in sorted(indexes[:3]):
        excerpt(path,start,min(start+5,len(lines)),'모듈 선언은 경계를, always 블록은 클럭 또는 조합 처리 방식을, assign/case는 신호 계산을 확인하는 지점입니다. 실제 입력과 조건은 아래 코드를 기준으로 설명합니다.')
page();h('7. 두 사람이 나눠 말하는 영어 발표 대본')
speeches=[
('1. 구조 | 나 | 보여줄 화면: 전체 흐름도','Our project is Utah Arcade, which combines a Tetris game and our original fighting game, ECE Showdown. One DE10-Lite FPGA receives two sets of joystick and button inputs. A computer runs the games, and a USB-to-UART converter connects the computer to the FPGA.','두 게임은 PC에서 실행하고, 하나의 FPGA가 두 플레이어의 입력을 받습니다.'),
('2. 배선 | 덕호 | 보여줄 화면: JP1 핀 표','Each switch connects its normally open terminal to an FPGA input and its common terminal to ground. The inputs are active low, so pressing a button makes the input zero. We use two breadboards and a shared board ground. The converter TX connects to FPGA RX, and converter RX connects to FPGA TX.','각 스위치는 NO를 입력, COM을 GND에 연결합니다. UART는 TX와 RX를 교차합니다.'),
('3. Verilog | 나 | arcade_top.v 18-31행','At the top level, SW9 selects either the external player-one controls or the on-board test switches. The two home buttons and KEY0 are combined into a back signal. The top module connects these signals to the rest of the system.','최상위 파일의 입력 선택과 HOME 결합을 설명합니다.'),
('4. 조합·순차 | 덕호 | debounce.v 12-27행','Combinational logic computes a result from current inputs and stored state. Sequential logic updates registers on a clock edge. Here, two registers synchronize the switch, and a counter waits for a stable input before changing the pressed signal.','동기화 플립플롭과 카운터로 스위치의 불안정한 변화를 처리합니다.'),
('5. UART | 나 | protocol.py 6-22행','We implemented the UART and packet handling with AI assistance. The FPGA sends player inputs and game status to the computer. The computer sends commands, including the game mode and hit events. CRC and session checks help reject invalid or stale messages.','UART는 AI 도움을 받았으며, 양방향 데이터와 검증 역할을 설명합니다.'),
('6. 게임 시연 | 덕호 | 실제 장치와 게임','First, we will show both players controlling the fighting game directly through the FPGA. Then we will use a home button to return and choose Tetris. We will also point out the time displayed on the seven-segment display.','실제 보드가 프로그래밍되고 동작하는지 미리 확인한 후 시연합니다.')]
for title,en,ko in speeches:sub(title);p(en,'KSpeech');p('한국어 해설: '+ko)
h('예상 질문과 답변')
for q,a in [('Why is the input active low?','The switch connects the input to ground when pressed; a pull-up keeps the released input high.'),('Why debounce?','Mechanical contacts can bounce. The filter waits for a stable value before reporting a change.'),('Does the FPGA draw the game?','No. The PC handles rendering and collision detection; the FPGA handles controls, selected game state, timing and communication.'),('Is the three-second countdown in the FPGA?','No. The PC displays it; the current FPGA state machine enters FIGHT when the validated start command arrives.'),('Why is a ground connection needed on the UART adapter?','Both devices need a common voltage reference for TX and RX signals.'),('Is this tested on the physical board?','Only claim physical testing after demonstrating it on the actual wired and programmed board.')]:sub('Q: '+q);p('A: '+a)
page();h('8. 출처 및 실제 시연 전 확인')
p('주요 파일: fpga/quartus/utah_arcade.qsf, fpga/rtl/*.v, docs/WIRING.md, common/protocol.py, common/serial_manager.py, common/tetris_serial.py, common/input_manager.py, game1/app.py. 3.3V JP7 및 JP1 물리 번호는 프로젝트에 보관된 docs/de10_schematic_reference.pdf와 DE10-Lite 보드 매뉴얼을 참고합니다.')
p('발표 전 실제 연결, 3.3V UART 로직, GND 공유, SW9 OFF, 최신 bitstream 다운로드, COM 포트, 1P/2P 버튼과 양쪽 HOME을 직접 확인하세요. 문서 생성만으로 하드웨어 동작이 입증되는 것은 아닙니다.')
def footer(canvas,doc):
    canvas.setFont('KR',8);canvas.setFillColor(colors.HexColor('#677989'));canvas.drawString(18*mm,12*mm,'Utah Arcade | FPGA Showcase');canvas.drawRightString(192*mm,12*mm,str(doc.page))
out.parent.mkdir(parents=True,exist_ok=True)
SimpleDocTemplate(str(out),pagesize=(210*mm,297*mm),leftMargin=18*mm,rightMargin=18*mm,topMargin=16*mm,bottomMargin=18*mm,title='Utah Arcade FPGA Showcase').build(story,onFirstPage=footer,onLaterPages=footer)
print(out)
