from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, KeepTogether

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/presentation/ECE_SHOWDOWN_Verilog_발표대본.pdf'
OUT.parent.mkdir(parents=True,exist_ok=True)
pdfmetrics.registerFont(TTFont('Korean','C:/Windows/Fonts/malgun.ttf'))
pdfmetrics.registerFont(TTFont('KoreanBold','C:/Windows/Fonts/malgunbd.ttf'))
styles=getSampleStyleSheet()
styles.add(ParagraphStyle(name='TitleKR',fontName='KoreanBold',fontSize=23,leading=33,spaceAfter=20,textColor=colors.HexColor('#172b4d')))
styles.add(ParagraphStyle(name='H1KR',fontName='KoreanBold',fontSize=16,leading=24,spaceBefore=12,spaceAfter=9,textColor=colors.HexColor('#123b64')))
styles.add(ParagraphStyle(name='H2KR',fontName='KoreanBold',fontSize=11,leading=18,spaceBefore=9,spaceAfter=4,textColor=colors.HexColor('#b02538')))
styles.add(ParagraphStyle(name='BodyKR',fontName='Korean',fontSize=9.4,leading=15.5,spaceAfter=7,wordWrap='CJK'))
styles.add(ParagraphStyle(name='SpeechKR',fontName='Korean',fontSize=9.4,leading=16,leftIndent=12,rightIndent=8,spaceAfter=9,borderColor=colors.HexColor('#a6c4df'),borderWidth=1,borderPadding=8,backColor=colors.HexColor('#f0f6fc'),wordWrap='CJK'))
story=[]
def p(s,sty='BodyKR'): story.append(Paragraph(escape(s),styles[sty]))
def h(s): p(s,'H1KR')
def sub(s): p(s,'H2KR')
def speech(s): p('발표 대본  |  '+s,'SpeechKR')
def page(): story.append(PageBreak())

p('ECE SHOWDOWN\nFPGA Verilog 발표 대본과 코드 해설','TitleKR')
p('ECE 3700 쇼케이스 준비용 | 현재 작업 폴더의 fpga/rtl 기준')
p('이 문서는 발표 때 코드 화면을 띄우고 해당 줄을 짚으며 설명할 수 있도록 작성했습니다. 사용자와 덕호의 역할은 연습을 위한 제안이며, 실제 각자의 작업 범위는 두 분이 확인해 조정하세요.')
p('중요: 소스 코드의 기능 분석이며 실제 보드 프로그래밍, 배선 및 동작 검증을 대신하지 않습니다. 줄 번호는 현재 파일 기준으로, 이후 수정하면 달라질 수 있습니다.')
h('발표 흐름: 약 8~12분')
p('1. 전체 시스템과 입력(사용자) → 2. 디바운스와 조합/순차 논리(덕호) → 3. 게임 FSM, 타이머, 체력과 점수(사용자) → 4. 7세그먼트와 테트리스(덕호) → 5. UART 및 정리(함께). 각자의 익숙한 모듈에 맞게 바꿔도 됩니다.')
h('실제 코드에서 주의할 점')
p('FPGA 상태 정의에는 COUNTDOWN이 있지만 begin_round에서 바로 FIGHT로 들어가며 countdown은 0입니다. 따라서 FPGA가 카운트다운을 실제로 세는 것처럼 설명하지 마세요. 화면의 연출과 FPGA 내부 상태는 구분해야 합니다.')
p('충돌 판정과 캐릭터 행동, 화면·게임 입력 해석은 PC가 수행합니다. FPGA는 입력 정리, 라운드 타이머, 체력·승수 상태를 유지하고 유효한 명령을 받아 결과를 전달합니다. PC가 화면만 그린다고 말하면 부정확합니다.')
page(); h('1. 전체 흐름과 핵심 개념')
speech('저희 시스템은 DE10-Lite의 50 MHz 클럭을 사용합니다. 두 플레이어의 버튼 입력을 동기화하고 디바운스한 후 PC에 전달합니다. PC는 게임을 실행하고 충돌 결과를 보내며, FPGA는 이를 검증한 이벤트에 따라 체력, 승수, 시간을 관리합니다. 통신 구현은 AI의 도움을 받았고, 지금은 직접 설명할 수 있는 핵심 회로를 중심으로 말씀드리겠습니다.')
p('흐름 A: 스위치 → arcade_top 입력 선택 → arcade_input과 debounce → arcade_system 입력 비트와 엣지 카운터 → 상태 패킷 → PC.')
p('흐름 B: PC 충돌 결과 → 수신 및 링크 검증 → match_engine → health_system / scoreboard / game_timer → arcade_system 표시 선택 → seven_segment 및 상태 패킷.')
p('조합 논리: 저장된 상태와 현재 입력으로 즉시 결과를 계산합니다. 예: 비교기, case 디코더, 삼항 연산 MUX. 순차 논리: 클럭 엣지에서 레지스터를 갱신하여 이전 상태를 기억합니다. 예: 카운터, 체력, 상태 레지스터.')
p('둘의 연결: 조합 논리가 조건과 다음 값을 만들고 순차 논리가 클럭에서 저장합니다. 저장된 값은 다시 조합 논리의 입력이 됩니다. 예: hp → 0 비교 → KO → end_round → 다음 클럭에 상태·승수 저장.')
p('always @(*)와 완전한 case는 조합 논리의 전형입니다. always @(posedge clk or negedge reset_n)은 클럭 기반 순차 논리와 active-low 비동기 리셋을 뜻합니다. reg라는 단어만으로 플립플롭이라고 판단하지 않습니다.')
speech('조합 논리와 순차 논리는 별도 시스템이 아니라 한 회로의 두 부분입니다. 예를 들어 체력과 데미지를 비교하고 뺄 값을 고르는 부분은 조합 논리이고, 그 결과를 다음 클럭에서 체력 레지스터에 저장하는 부분은 순차 논리입니다.')

sections=[
('2. arcade_top.v — 외부 핀과 시스템 연결','사용자',[
('2~12행','클럭, 스위치, KEY, P1/P2 입력, UART, LED, HEX 포트를 정의합니다. QSF의 물리 핀 설정과 연결되는 최상위 경계입니다.'),
('13~16행','reset_pipe는 초기값 00에서 클럭마다 01, 11로 변합니다. reset_pipe[1]이 리셋을 해제하며 KEY0는 시스템 리셋이 아니라 BACK 입력입니다. 초기값 지원은 FPGA 합성 환경에 의존합니다.'),
('17~22행','SW9에 따라 보드 SW 또는 외부 P1 입력을 선택하는 조합 MUX입니다. ~SW는 active-high 스위치를 active-low 신호로 변환합니다.'),
('23~26행','arcade_system을 인스턴스화합니다. P2 SPECIAL은 별도 핀으로 최상위 비트에 들어갑니다. P1 SPECIAL은 START_N/KEY1 경로로 처리됩니다.')],
'이 파일은 실제 핀과 내부 모듈을 연결합니다. SW9로 테스트 입력과 외부 입력을 고르는 부분은 조합 논리이고, 전원 직후 리셋을 풀어 주는 shift register는 순차 논리입니다.'),
('3. arcade_input.v / debounce.v — 두 플레이어의 입력 정리','덕호',[
('arcade_input 3~16행','8개 비트 각각에 debounce 인스턴스를 하나씩 연결하는 구조적 모듈입니다. arcade_system은 이 모듈을 P1과 P2에 각각 한 번 사용합니다.'),
('debounce 3~10행','COUNT_MAX는 유지해야 할 클럭 수이며 sync_a, sync_b는 2단 동기화 레지스터, count는 안정 시간 카운터입니다. 상위에서 250000을 전달하므로 50 MHz에서 약 5 ms입니다. 모듈의 단독 기본값 500000과 구분합니다.'),
('12~20행','비동기 active-low reset 시 입력 동기화 단계는 1, pressed와 count는 0. 그 외 매 클럭 sync_a에 외부 입력을, sync_b에 이전 sync_a를 저장해 비동기 입력의 메타안정성 위험을 줄입니다.'),
('21~27행','반전한 동기 입력이 현재 pressed와 같으면 count를 0으로 되돌립니다. 다르면 지속 시간 카운트, COUNT_MAX에 도달하면 pressed를 반전 입력으로 갱신합니다. 중간에 기존 상태로 돌아오면 카운트가 초기화됩니다.')],
'버튼은 스위치 접점 때문에 짧은 시간 흔들릴 수 있습니다. 2단 플립플롭으로 외부 입력을 클럭 영역에 가져오고, 약 5 ms 안정적인 변경만 pressed에 저장합니다. 비교는 조합 논리이고 동기화와 카운터는 순차 논리입니다.'),
('4. arcade_system.v — 전체 회로 조립','사용자',[
('1~22행','클럭 50 MHz, UART 속도, 디바운스 250000, 라운드 60초를 지정합니다. P1과 P2 각 8채널 및 START, MENU, BACK 필터를 연결합니다.'),
('23~35행','이전 입력을 저장하고 현재 입력 AND NOT 이전 입력을 검사해 눌림 상승 에지를 검출합니다. 각 플레이어의 UP, PUNCH, KICK 눌림 횟수를 8비트 카운터로 저장해 짧은 입력도 통신에서 추적합니다. 카운터는 256에서 순환합니다.'),
('38~56행','모드와 테트리스 실행 상태를 저장합니다. game_p1은 start_level을 bit 7에 넣고 하위 7비트를 연결하는 조합 신호입니다. 테트리스 stopwatch는 연결과 모드, 실행 상태가 모두 참일 때만 동작합니다.'),
('63~97행','수신, 명령 파싱, 링크 관리 모듈을 연결합니다. HELLO 명령으로 모드 선택, HEARTBEAT로 테트리스 run과 restart epoch를 갱신합니다.'),
('98~108행','유효한 시작 명령, 세션, round_id, 격투 모드를 검사한 fight_start_command로 엔진을 시작합니다. MENU 상승 에지 또는 링크 초기화가 경기 초기화를 요청합니다.'),
('109~129행','50 MHz / 100 기준 상태 보고 요청을 생성합니다. 모드별 상태를 MUX로 선택하여 P1/P2 입력, 체력 등과 함께 패킷을 구성합니다. status_tx는 요청 시 바쁘면 즉시 새 패킷을 시작하지 않습니다.'),
('131~146행','격투 모드의 시간·대략적인 체력·승수와 테트리스 분초를 선택하여 7세그먼트에 보냅니다. HP 90~100은 9로 표시합니다. 모드 선택과 십진수 분리는 조합 논리입니다.')],
'이 모듈은 입력 필터, 게임 엔진, 통신과 표시를 묶는 중심입니다. 이전 버튼을 플립플롭에 저장한 뒤 현재 값과 비교하여 새로 눌린 순간만 카운트합니다. 또한 테트리스와 격투 게임 중 어떤 정보를 보낼지 선택합니다.'),
('5. match_engine.v — 게임의 상태 머신','사용자',[
('18~27행','READY, COUNTDOWN, FIGHT, ROUND_OVER, GAME_OVER 상수와 상태 조건을 선언합니다. begin_round, active, end_round, second_tick, accept_hit은 비교와 논리 연산으로 만든 조합 신호입니다.'),
('28~37행','damage 함수의 case는 공격 코드 1, 2, 3, 4를 각각 8, 12, 2, 3 데미지로 변환하는 조합 lookup table입니다. 나머지는 0입니다.'),
('38~48행','타이머, 체력, 점수 모듈을 인스턴스화하고 동일한 clk와 조건 신호를 전달합니다. hit1은 P1이 받는 피해, hit2는 P2가 받는 피해입니다.'),
('49~60행','비동기 reset과 clear_match는 READY로 초기화합니다. begin_round면 FIGHT로 즉시 들어가고 round_id를 올립니다. phase는 FIGHT 중 클럭을 세고 1초 기준에서 0으로 돌아갑니다.'),
('61~68행','KO 또는 시간 초과로 end_round가 참이면 다음 클럭에 ROUND_OVER와 winner를 저장합니다. 점수 모듈도 같은 end_round를 받아 승수를 갱신합니다. 다음 사이클에 match_done이 참이면 GAME_OVER가 됩니다.')],
'이 FSM의 상태는 플립플롭에 저장되고, 다음 상태를 결정하는 조건은 현재 상태와 입력의 조합 논리입니다. FIGHT 중 체력이 0이 되거나 시간이 끝나면 라운드 종료를 발생시키고 승자를 기록합니다.'),
('6. game_timer.v / health_system.v / scoreboard.v','덕호',[
('game_timer 12~18행','리셋이나 round_start 때 60초로 초기화하고, fight_active와 tick_1hz가 동시에 참이며 0이 아닐 때 1 감소합니다. timeout 비교는 조합, seconds 레지스터는 순차입니다.'),
('health_system 15~30행','리셋과 라운드 시작이 데미지보다 우선입니다. 격투 중 hit이 있으면 (damage >= health) ? 0 : health - damage를 저장하여 언더플로를 막습니다. 두 플레이어의 if가 독립이므로 동시 피격도 반영됩니다. 0 비교가 KO 출력입니다.'),
('scoreboard 13~27행','리셋/새 경기 때 승수 0. round_end에서 체력 비교로 승자만 1승 증가, 동점은 변화 없음. 어느 한쪽 2승이면 match_done 조합 출력입니다.')],
'체력은 8비트 레지스터에 저장하고, 받은 피해가 남은 체력 이상이면 0으로 고정합니다. 라운드 종료 시 두 체력을 비교해 승자에게 1승을 주며, 누군가 2승이면 경기 종료 신호가 만들어집니다.'),
('7. seven_segment.v / tetris_stopwatch.v','덕호',[
('seven_segment 1~20행','4비트 숫자를 case로 7비트 gfedcba 출력에 매핑합니다. active-low이므로 0은 점등, 1은 소등입니다. default는 모두 꺼짐. 모든 분기가 값을 배정하므로 latch 없이 조합 디코더가 됩니다.'),
('tetris_stopwatch 12~21행','divider, minutes, seconds는 순차 레지스터입니다. reset 또는 clear 시 00:00과 divider 0으로 초기화합니다.'),
('22~33행','run일 때 50,000,000클럭을 세어 초를 증가시키고 59초 다음에는 분을 증가시킵니다. 99:59에서 정지합니다. run이 0이면 분·초와 분수초 divider를 유지하여 이어서 재개합니다.')],
'숫자를 7개 LED 패턴으로 바꾸는 것은 메모리가 필요 없는 조합 디코더입니다. 반면 테트리스 스톱워치는 클럭을 세고 시간 값을 기억하므로 순차 회로입니다. 같은 50 MHz 클럭을 쓰고 별도의 파생 클럭을 만들지 않습니다.'),
('8. UART 관련 파일 — AI 도움을 받은 부분','함께',[
('uart_rx.v 12~49행','RX 2단 동기화, 시작 비트 중앙 확인, 데이터 8비트와 정지 비트 수신. 올바른 stop bit면 data와 valid를 갱신합니다.'),
('uart_tx.v 14~52행','start 시 데이터 저장, start / 8 data / stop 비트를 차례로 출력하는 8N1 FSM. 약 434클럭/비트의 정수 분주를 사용합니다.'),
('command_rx.v 10~40행','12바이트 이동 윈도우와 새 CRC 바이트로 헤더 및 CRC를 검사하고 opcode, session, sequence, round_id, arg를 추출합니다.'),
('status_tx.v 7~45행','요청 시 27바이트 payload를 스냅샷으로 저장하고 각 바이트와 CRC를 UART로 보냅니다. busy/done으로 송신을 순서대로 제어합니다.'),
('link_control.v 10~40행','HELLO로 세션 설정, HEARTBEAT로 watchdog 갱신, 약 500 ms 무응답 시 연결 해제·초기화. HIT는 다음 시퀀스와 세션, 현재 라운드, 인수 범위를 확인하여 중복·오래된 이벤트가 중복 반영되지 않게 합니다.')],
'UART와 패킷 처리 부분은 AI 도움을 받아 구현했습니다. 저희는 이 부분을 통해 FPGA가 입력과 상태를 PC에 보내고, PC가 시작 명령과 충돌 결과를 보내는 인터페이스로 사용합니다. 세션과 검증을 통해 오래되거나 중복된 이벤트가 경기에 적용되는 것을 방지합니다.')]
for title,who,items,script in sections:
 page();h(title);p('추천 발표자: '+who)
 for lines,desc in items: sub(lines);p(desc)
 speech(script)

page();h('9. 두 사람이 이어서 말하는 발표 대본')
speech('사용자: 저희 게임은 FPGA가 두 플레이어의 외부 입력을 받고 경기의 시간, 체력과 승수를 관리합니다. PC에서는 게임 화면, 캐릭터 움직임, 공격과 충돌 판정을 수행합니다. 두 장치는 USB-UART로 상태와 이벤트를 교환합니다.')
speech('덕호: FPGA 입력은 active-low입니다. 버튼이 눌리면 0이 들어오고 디바운스 모듈이 이를 동기화하고 안정화한 뒤 내부의 pressed 1로 변환합니다. P1과 P2에 동일한 입력 모듈을 각각 인스턴스화했기 때문에 두 입력이 독립적으로 처리됩니다.')
speech('사용자: 상태 머신은 READY, FIGHT, ROUND_OVER, GAME_OVER를 사용합니다. COUNTDOWN 상수도 정의되어 있지만 현재 FPGA 흐름은 시작 시 바로 FIGHT로 갑니다. 조건 계산은 조합 논리, 상태 저장은 순차 논리입니다.')
speech('덕호: 시간은 50 MHz 클럭으로 계산합니다. 1초가 되었다는 enable 조건을 만들어 타이머를 1 감소시키므로 새 클럭을 생성하지 않습니다. 7세그먼트 출력은 case로 숫자를 패턴에 대응시키는 조합 논리입니다.')
speech('사용자: PC가 충돌 결과를 보내면 FPGA가 세션과 이벤트를 검증한 뒤 공격 코드에 해당하는 피해를 체력에서 빼고, 0보다 작아지지 않도록 제한합니다. 시간이 끝나거나 체력이 0이면 점수를 갱신합니다.')
speech('덕호: 통신과 패킷 처리 구현에는 AI 도움을 받았습니다. 그 외 모듈에 대해서는 여기 보이는 코드와 테스트를 바탕으로 입력 동기화, 타이머, 체력과 FSM의 동작을 설명드렸습니다.')

page();h('10. 예상 질문과 답변')
qa=[('왜 동기화 플립플롭이 두 개입니까?','스위치는 클럭과 무관하게 변하므로 첫 번째 플립플롭이 메타안정성에 들어갈 가능성이 있습니다. 두 번째 단계를 추가해 전파 위험을 줄입니다. 위험이 완전히 사라진다는 뜻은 아닙니다.'),('5 ms는 어떻게 계산합니까?','상위 모듈이 COUNT_MAX=250000을 전달하고 50 MHz이므로 250000 / 50000000 = 0.005초입니다. 독립 debounce 기본값은 500000입니다.'),('왜 nonblocking <=를 사용합니까?','클럭 레지스터들이 같은 엣지의 이전 값을 바탕으로 함께 갱신되는 동작을 표현하고 시뮬레이션 순서 의존성을 줄이기 위해서입니다.'),('assign이나 reg만 보고 조합/순차를 결정할 수 있나요?','아니요. always @(*)에서 완전히 할당되는 reg 출력은 조합 논리일 수 있습니다. 엣지 민감 블록에서 저장되는지와 이전 상태가 필요한지를 봅니다.'),('FIGHT가 시작되면 카운트다운하나요?','FPGA match_engine의 현재 begin_round 경로는 FIGHT로 바로 전이하고 countdown을 0으로 설정합니다. 별도의 게임 화면 연출과 구분해야 합니다.'),('동시 피격과 동점은 어떻게 처리하나요?','health_system의 두 if는 독립이므로 두 체력을 같은 클럭에 갱신할 수 있습니다. 라운드 종료 시 체력이 같으면 winner=0이고 승수는 증가하지 않습니다.'),('왜 UART가 하나인데 두 사람이 조작하나요?','FPGA가 P1과 P2를 각각 독립적으로 읽고 상태 프레임에 양쪽 비트를 넣어 한 연결로 보냅니다. 별도 P2 UART는 필수가 아닙니다.'),('KEY0는 리셋인가요?','현재 arcade_top에서는 KEY0가 back_n으로 연결됩니다. reset_pipe는 전원 시작 시 내부 리셋을 제공합니다. 링크 초기화 또는 MENU는 게임 상태 초기화에 쓰입니다.'),('무엇을 직접 만들었나요?','실제 작업 분담에 맞춰 사실대로 답하세요. UART에 AI의 도움을 받았다는 내용만으로 나머지를 전부 직접 작성했다고 단정하지 않습니다.'),('하드웨어로 검증했나요?','실제로 실행한 시뮬레이션과 보드 테스트만 말씀하세요. 소스나 테스트벤치의 존재만으로 물리적 동작이 검증된 것은 아닙니다.')]
for q,a in qa: sub('Q. '+q);p('A. '+a)
page();h('11. 파일 목록과 실습 순서')
p('설계 RTL 15개: arcade_top, arcade_system, arcade_input, debounce, match_engine, game_timer, health_system, scoreboard, seven_segment, tetris_stopwatch, uart_rx, uart_tx, command_rx, status_tx, link_control. 모두 fpga/rtl 폴더의 .v 파일입니다.')
p('Quartus 설정: fpga/quartus/utah_arcade.qsf는 최상위 모듈, 소스, 핀과 전기 표준을 지정하고, .qpf는 프로젝트 파일, .sdc는 타이밍 제약입니다. backup.qsf는 별도 백업이므로 실제 컴파일한 프로젝트 설정과 혼동하지 마세요.')
p('테스트벤치: fpga/tb의 tb_io, tb_link, tb_match, tb_system, tb_tetris_stopwatch, tb_p2_input은 해당 회로를 자극하고 결과를 점검하는 시뮬레이션용 코드입니다. tb_p2_input의 존재는 실제 보드 검증을 의미하지 않습니다.')
p('연습: 코드 줄 번호를 보며 (1) 입력 한 번 누르기, (2) 눌림 카운터가 바뀌는 순간, (3) 한 번 피격 시 damage 계산과 hp 저장, (4) KO와 점수 갱신의 클럭 순서, (5) 1초 시간 감소를 각자 설명해 보세요.')
p('기준 자료: fpga/rtl/*.v 및 fpga/quartus/utah_arcade.qsf, 2026-12-01 기준 파일 스냅샷. 기존 docs/SHOWCASE_VERILOG_GUIDE_KO.md는 참고했으나 COUNTDOWN, KEY0, PC 역할 등은 실제 RTL 기준으로 정정했습니다.')

page();h('12. 실제 Verilog 코드와 줄별 해설')
p('아래에는 현재 fpga/rtl의 실제 코드를 파일별로 빠짐없이 수록합니다. 왼쪽 숫자는 원본 파일의 줄 번호입니다. 긴 줄은 화면 폭에 맞춰 다음 줄로 이어지며, 이어진 줄에는 번호 대신 ↳ 표시가 붙습니다. 각 코드 묶음 뒤 해설에서 핵심 동작과 조합·순차 논리를 설명합니다. UART 파일은 AI 도움을 받은 부분으로 표시했습니다.')
import textwrap
from reportlab.platypus import Preformatted
styles.add(ParagraphStyle(name='CodeKR',fontName='Courier',fontSize=7.2,leading=9.3,leftIndent=2,spaceBefore=4,spaceAfter=6))
code_notes={
'arcade_top.v':[(1,12,'모듈 경계: 클럭, 입력, UART, LED 및 HEX 포트를 선언합니다. input/output은 외부 배선과 모듈의 연결 방향입니다.'),(13,20,'reset_pipe는 2비트 순차 레지스터입니다. 클럭이 들어올 때 00 → 01 → 11로 이동해 전원 직후 reset_n을 해제합니다.'),(21,22,'삼항 연산자는 SW9에 따라 보드 스위치와 외부 P1 핀을 고르는 조합 MUX입니다. ~는 active-high 보드 스위치를 active-low로 변환합니다.'),(23,27,'arcade_system 인스턴스의 각 포트를 연결합니다. P2 SPECIAL을 p2_n 최상위 비트에 결합하고, P1 SPECIAL은 start_n 경로로 들어갑니다.')],
'arcade_input.v':[(1,8,'8비트 controls_n을 받아 8비트 pressed를 출력하는 포트 및 파라미터입니다.'),(9,17,'D0~D7은 서로 독립적인 debounce 회로의 인스턴스입니다. 각 회로가 다른 비트 하나를 처리하며, 이 파일 자체는 연결 구조를 정의합니다.')],
'debounce.v':[(1,11,'COUNT_MAX와 입력·출력, 2단 동기화 플립플롭과 안정 시간 카운터를 선언합니다.'),(12,20,'reset_n이 0이면 초기화합니다. 매 클럭 sync_a는 외부 입력을, sync_b는 이전 sync_a를 저장하여 비동기 입력의 메타안정성 전파 위험을 줄입니다.'),(21,30,'입력과 현재 출력이 같으면 카운터를 지웁니다. 다르면 안정적으로 유지된 클럭 수를 세고 기준에 도달하면 pressed를 갱신합니다. 비교는 조합, count와 pressed 저장은 순차입니다.')],
'arcade_system.v':[(1,22,'매개변수와 외부 포트 선언 후 1P·2P 입력 필터, START·MENU·BACK 필터를 연결합니다.'),(23,36,'이전 값을 레지스터에 저장하고 현재가 1, 이전이 0일 때 해당 에지 카운터를 증가시킵니다. 카운터는 8비트로 순환합니다.'),(37,56,'모드·테트리스 상태 선언, P1의 SPECIAL을 bit 7에 결합하는 조합 논리, 테트리스 스톱워치 연결입니다.'),(57,67,'UART 수신, 명령 해석, 링크 관리 인스턴스를 연결합니다.'),(68,97,'모드, 테트리스 실행 상태와 재시작 epoch를 클럭에 맞춰 저장합니다. HELLO 및 HEARTBEAT 조건은 조합 비교이고 저장은 순차 논리입니다.'),(98,108,'세션과 round_id가 일치하는 격투 시작 명령을 만들고 match_engine에 연결합니다.'),(109,129,'약 100 Hz 보고 주기 카운터와 모드별 데이터 선택, 상태 패킷 구성 및 송신기 연결입니다.'),(130,148,'격투/테트리스에 따라 표시 값을 선택하고 숫자를 7세그먼트로 변환합니다. 비교, 나눗셈, MUX 및 표시 디코딩은 조합 논리입니다.')],
'match_engine.v':[(1,20,'라운드 상태, 타이머, 체력, 승수 포트와 상태 상수, phase 카운터 선언입니다.'),(21,27,'begin_round, active, end_round, second_tick, accept_hit은 저장된 상태와 현재 입력을 조합한 조건 신호입니다.'),(28,37,'공격 코드 1~4를 각각 8, 12, 2, 3 데미지로 바꾸는 조합 lookup table입니다.'),(38,48,'타이머, 체력 및 점수 하위 모듈에 클럭과 제어 신호를 연결합니다.'),(49,60,'리셋·경기 초기화·시작에 우선순위를 부여해 상태와 round_id를 갱신하며 FIGHT 중 1초를 세는 phase를 유지합니다.'),(61,71,'종료 조건에서 승자와 ROUND_OVER를 저장하고 2승이 확인되면 GAME_OVER로 전이합니다. 현재 코드는 시작 후 COUNTDOWN을 거치지 않습니다.')],
'game_timer.v':[(1,11,'초깃값, 클럭, 시작, 실행, 1초 펄스, 남은 시간과 timeout 인터페이스입니다.'),(12,19,'reset/round_start 시 초기값을 저장하고 fight_active와 tick_1hz가 참일 때 초를 감소시킵니다. 0 비교는 조합, seconds 저장은 순차입니다.')],
'health_system.v':[(1,14,'두 플레이어의 피격 신호, 데미지, 체력 및 KO 출력을 선언합니다.'),(15,21,'비동기 리셋 또는 라운드 시작에 체력을 100으로 초기화합니다.'),(22,31,'피격이면 비교와 뺄셈을 통해 0 미만이 되지 않도록 다음 체력을 계산해 저장합니다. 두 플레이어가 동시에 피격될 수 있으며 0 비교는 조합 출력입니다.')],
'scoreboard.v':[(1,12,'체력, 라운드 종료, 승수 및 경기 종료 신호 인터페이스입니다.'),(13,26,'초기화 우선순위 후 라운드 종료에서 체력이 더 큰 플레이어의 승수를 갱신합니다. 동점은 증가하지 않습니다.'),(27,28,'어느 승수가 2인지 비교하는 조합 출력입니다.')],
'seven_segment.v':[(1,6,'숫자 입력을 active-low gfedcba 패턴으로 변환하는 조합 블록을 선언합니다.'),(7,21,'각 숫자에 대한 LED 패턴과 default 소등을 지정합니다. 모든 경우 출력이 지정되므로 latch가 필요 없습니다.')],
'tetris_stopwatch.v':[(1,12,'50 MHz를 기준으로 분·초와 분수초 카운터를 관리합니다.'),(13,21,'reset 또는 clear 시 divider와 분·초를 0으로 초기화합니다.'),(22,35,'run일 때 클럭을 세고 1초 경계에서 초를 늘립니다. 59초 후 분 증가, 99:59에서 정지하며 pause 시 divider를 포함한 상태를 유지합니다.')],
'uart_rx.v':[(1,18,'AI 도움: 8N1 수신기의 클럭 분주, 상태와 동기화·수신 레지스터 선언입니다.'),(19,33,'RX 2단 동기화 후 시작 비트의 중심을 확인합니다.'),(34,54,'비트별로 샘플해 shift에 저장하고 정상 stop bit에 data와 valid를 갱신합니다.')],
'uart_tx.v':[(1,19,'AI 도움: 송신 상태, 비트 주기 카운터, 데이터 레지스터 정의입니다.'),(20,37,'리셋 및 유휴 상태, start 요청 시 데이터 보관과 start bit 출력입니다.'),(38,54,'8개 데이터 비트와 stop bit를 정해진 시간 동안 출력하고 done을 표시합니다.')],
'command_rx.v':[(1,24,'AI 도움: 패킷 윈도우와 CRC-8 함수를 정의합니다. CRC 계산은 입력 비트로부터 결과를 만드는 조합 함수입니다.'),(25,42,'수신 바이트를 이동 윈도우에 저장하고 헤더·CRC가 유효한 경우 명령 필드와 valid를 레지스터에 기록합니다.')],
'status_tx.v':[(1,24,'AI 도움: 상태 데이터 저장 공간과 바이트 선택, CRC 함수 선언입니다.'),(25,46,'UART 송신기를 연결하고 요청 시 스냅샷을 잡아 payload와 CRC를 busy/done에 맞춰 차례대로 보냅니다.')],
'link_control.v':[(1,14,'AI 도움: 세션, 시퀀스, HEARTBEAT 및 watchdog 검증에 필요한 포트와 조합 조건입니다.'),(15,32,'HELLO와 HEARTBEAT에서 연결과 watchdog을 관리하고 일정 시간 무응답이면 연결 해제 및 초기화를 요청합니다.'),(33,43,'올바른 다음 시퀀스를 확인해 중복을 방지하고 연결, 라운드, 인수 범위가 유효할 때만 hit_valid를 발생시킵니다.')],
}
order=['arcade_top.v','arcade_system.v','arcade_input.v','debounce.v','match_engine.v','game_timer.v','health_system.v','scoreboard.v','seven_segment.v','tetris_stopwatch.v','uart_rx.v','uart_tx.v','command_rx.v','status_tx.v','link_control.v']
for filename in order:
 page();h('실제 코드: '+filename)
 lines=(ROOT/'fpga/rtl'/filename).read_text(encoding='utf-8').splitlines()
 for start,end,note in code_notes[filename]:
  end=min(end,len(lines))
  if start>end: continue
  sub(f'{start}~{end}행')
  code=[]
  for num in range(start,end+1):
   content=lines[num-1].expandtabs(4)
   chunks=textwrap.wrap(content,width=85,replace_whitespace=False,drop_whitespace=False,break_long_words=True,break_on_hyphens=False) or ['']
   code.append(f'{num:3}  '+chunks[0])
   code.extend('     '+chunk for chunk in chunks[1:])
  story.append(Preformatted('\n'.join(code),styles['CodeKR'],maxLineLength=1000))
  p('해설: '+note)

def footer(c,doc):
 c.setFont('Korean',8);c.setFillColor(colors.HexColor('#6b7280'));c.drawString(18*mm,12*mm,'ECE SHOWDOWN  |  Verilog 쇼케이스');c.drawRightString(192*mm,12*mm,str(doc.page))
SimpleDocTemplate(str(OUT),pagesize=(210*mm,297*mm),rightMargin=18*mm,leftMargin=18*mm,topMargin=17*mm,bottomMargin=20*mm,title='ECE SHOWDOWN Verilog 발표대본').build(story,onFirstPage=footer,onLaterPages=footer)
print(OUT)
