# 쇼케이스용 Verilog 설명 가이드 (Combinational / Sequential)

작성: 2026-12-01. 설계 파일은 `fpga/rtl/` 아래 15개입니다.

UART 통신 파트는 "AI 도움을 받았다"고 말하고 자세히 설명하지 않는 부분입니다. 해당 파일:
- `uart_rx.v`, `uart_tx.v`
- 패킷 처리: `command_rx.v`, `status_tx.v`
- 연결 관리: `link_control.v`

---

## 1. 시작 멘트 (30초)

> "FPGA는 이 게임의 **심판** 역할을 합니다. 버튼 입력을 받고, 라운드 시간·체력·승수를 직접 계산하고, 7세그먼트에는 시간만 보여 줍니다(스트리트 파이터: 99초 타이머, 테트리스: 플레이 시간). PC는 그림만 그리고, 누가 맞았는지만 FPGA에 알려 줍니다. 모든 회로는 50 MHz 클럭 하나로 동작합니다."

신호 흐름도 (손으로 그려도 좋습니다):

```
버튼 ──► debounce ──► (UART) ──► PC 화면
PC "맞았다" ──► match_engine ──► health / timer / scoreboard
game_timer (99초) 또는 tetris_stopwatch (MM:SS) ──► 7세그먼트 (시간만)
```

---

## 2. Combinational logic: "기억이 없고, 지금 입력만으로 출력이 정해짐"

코드에서는 `assign`이나 `always @(*)`로 쓰입니다.

| 예시 | 위치 | 설명 멘트 |
|---|---|---|
| **7세그먼트 디코더** | `seven_segment.v` 전체 | "0~9 숫자 4비트를 받아서 켜질 세그먼트 7개를 `case`문으로 바로 정합니다. 진리표를 그대로 코드로 옮긴 것이고 저장하는 값이 없어서 combinational입니다. DE10-Lite는 active-low라서 0이 켜짐입니다." |
| **자릿수 나누기** | `arcade_system.v`의 `d0 = display_time % 10`, `d1 = display_time / 10` | "예를 들어 45초면 4와 5로 나눠서 7세그먼트 두 개에 보냅니다." |
| **MUX (선택기)** | `arcade_top.v`의 `SW[9] ? ~SW[6:0] : P1_N` | "SW9가 켜지면 보드 스위치, 꺼지면 외부 조이스틱을 고르는 2:1 MUX입니다." |
| **MUX (모드 선택)** | `arcade_system.v`의 `mode_tetris ? ... : ...` | "테트리스면 스톱워치를, 격투 게임이면 라운드 시간과 체력을 보여 줍니다." |
| **비교기** | `game_timer.v`: `timeout = (seconds == 0)`<br>`health_system.v`: `p1_ko = (p1_health == 0)`<br>`scoreboard.v`: `match_done = (wins == 2)` | "레지스터 값을 비교만 하는 게이트라서 combinational입니다." |
| **데미지 표 (lookup table)** | `match_engine.v`의 `function damage` | "PC가 보낸 공격 코드 1~4를 데미지 8, 12, 2, 3으로 바꾸는 `case`문입니다." |
| **체력이 0 밑으로 안 내려가게 하는 뺄셈** | `health_system.v`의 `(damage >= health) ? 0 : health - damage` | "비교기와 뺄셈기와 MUX의 조합입니다. 체력이 음수가 되지 않습니다." |

**핵심 한 줄:** 순수 combinational 모듈은 `seven_segment.v`이고, 나머지 모듈 안에서는 비교기·MUX·뺄셈기가 sequential 회로의 "다음 값"을 계산하는 역할을 합니다.

---

## 3. Sequential logic: "클럭마다 값을 저장하고, 이전 값이 다음 값에 영향을 줌"

코드에서는 `always @(posedge clk or negedge reset_n)`과 non-blocking `<=`가 쓰입니다.

### 3-1. `debounce.v`: 플립플롭 2개 + 카운터
> "버튼은 누를 때 수 ms 동안 0과 1을 왔다 갔다 합니다. 먼저 플립플롭 2개(`sync_a`, `sync_b`)로 비동기 입력을 클럭에 맞추고(동기화), 입력이 바뀐 상태로 5 ms(250,000클럭) 동안 유지되어야 출력을 바꿉니다. 중간에 다시 바뀌면 카운터를 0으로 리셋합니다."

- 플레이어당 8개씩 16개(P1 SPECIAL 포함), 그리고 MENU, BACK까지 총 18개가 쓰입니다. `arcade_input.v`는 debounce 8개를 이어 붙이기만 한 구조적 모듈입니다.

### 3-2. `game_timer.v`: 다운 카운터
> "라운드 시작 때 99를 넣고, 1초마다 1씩 줄입니다. 0이 되면 멈춥니다."

- 1초 펄스는 `match_engine`의 `phase` 카운터가 50,000,000클럭마다 한 번 만듭니다.
- **클럭을 새로 만들지 않고, 같은 50 MHz 클럭에 enable 신호만 주는 방식**이라 타이밍 문제가 없습니다.

### 3-3. `health_system.v`: 우선순위가 있는 레지스터
> "리셋이 1순위, 라운드 시작이 2순위, 맞았을 때 깎기가 3순위입니다. `if / else if` 순서가 곧 우선순위입니다."

### 3-4. `scoreboard.v`: 승수 카운터
> "라운드가 끝나는 순간 체력이 더 많은 쪽의 승수를 1 올립니다. 2승이면 `match_done`이 됩니다."

### 3-5. `tetris_stopwatch.v`: 분주기 + 60진 카운터
> "50,000,000클럭을 세서 1초를 만들고, 초가 59에서 넘어가면 0으로 돌아가며 분을 1 올립니다. 99:59에서 멈춥니다. `run`이 0이면 값을 유지해서 일시정지가 됩니다."

### 3-6. `match_engine.v`: FSM (가장 중요하니 상태도를 그려서 보여 주세요)

```
         START 명령
 READY ───────────► FIGHT ── KO 또는 시간 0 ──► ROUND_OVER
   ▲                  ▲                            │
   │                  └──── 다음 라운드 START ───────┤ (아직 2승 없음)
   │                                               │ 누군가 2승
   └──── MENU / 연결 끊김 ◄──── GAME_OVER ◄──────────┘
```

- **상태 레지스터** `state`: sequential.
- **다음 상태 조건** `begin_round`, `end_round`: combinational.
- 즉 FSM은 "combinational(다음 상태 계산) + sequential(상태 저장)"의 대표 예입니다.

### 3-7. `arcade_system.v`: 엣지 검출기
> "버튼의 이전 값을 레지스터 `prev1`에 저장하고, `현재 AND NOT 이전`이면 '방금 눌림'입니다. 플립플롭 1개와 AND 게이트 1개입니다. 눌릴 때마다 카운터 `e10` 등을 1씩 올려서, PC가 짧은 터치를 놓치지 않게 합니다."

### 3-8. `arcade_top.v`: 전원 켤 때 리셋
> "2비트 시프트 레지스터 `reset_pipe`가 전원이 켜진 뒤 2클럭 후에 리셋을 풀어 줍니다."

---

## 4. 2인용 (2026-12-01 추가)

> "Player 1과 Player 2는 **똑같은 `arcade_input` 모듈을 두 번 인스턴스**해서 만듭니다. 하드웨어를 복사해 쓰는 것이라 코드를 새로 짤 필요가 없습니다. P2의 SPECIAL 버튼(JP1 21번 핀, PIN_AB11)을 추가해서 두 플레이어 모두 8개 버튼을 씁니다."

---

## 5. 예상 질문과 답

- **Q. 왜 버튼을 바로 안 쓰고 debounce를 하나요?**
  A. 기계식 스위치가 튀어서 한 번 눌러도 여러 번 눌린 것으로 인식되기 때문입니다. 또 비동기 입력은 metastability가 생길 수 있어서 플립플롭 2개로 동기화합니다.
- **Q. `=`과 `<=`의 차이는?**
  A. combinational(`always @(*)`)에는 blocking `=`, 클럭 always 블록에는 non-blocking `<=`를 써서 모든 레지스터가 같은 클럭 엣지에 동시에 바뀌게 했습니다.
- **Q. 1초는 어떻게 만들었나요?**
  A. 50 MHz 클럭을 50,000,000번 세는 카운터로 한 클럭짜리 펄스를 만들고, 그걸 enable로 씁니다. 클럭 자체를 나누지 않습니다.
- **Q. 리셋은 동기인가요, 비동기인가요?**
  A. `negedge reset_n`이 감지 목록에 있으므로 비동기 리셋입니다.
- **Q. 어디까지 직접 했나요?**
  A. 입력 처리, 타이머, 체력, 점수, FSM, 7세그먼트 표시는 직접 설계했고, UART 통신 파트는 AI 도움을 받았습니다.

---

## 6. 핀 배치 요약

자세한 내용은 `docs/WIRING.md`를 보세요.

| 기능 | P1 핀 (JP1 번호) | P2 핀 (JP1 번호) |
|---|---|---|
| UP | V10 (1) | W5 (13) |
| DOWN / 막기 | W10 (2) | AA15 (14) |
| LEFT | V9 (3) | AA14 (15) |
| RIGHT | W9 (4) | W13 (16) |
| PUNCH | V8 (5) | W12 (17) |
| KICK | W8 (6) | AB13 (18) |
| SKILL | Y11 (20) | AB12 (19) |
| SPECIAL | V7 (7), 또는 KEY1 | AB11 (21) |

| 기타 | 핀 (JP1 번호) |
|---|---|
| MENU | W7 (8) |
| UART TX → 어댑터 RX | W6 (9) |
| 어댑터 TX → UART RX | V5 (10) |
| 5V (연결 금지) | (11) |
| GND | (12), (30) |
| 3.3V | (29) |
| KEY0 = 메뉴로 돌아가기 (BACK) | B8 |
| KEY1 = SPECIAL / 일시정지 | A7 |
| SW9 = 보드 스위치 테스트 모드 | F15 |
| 클럭 50 MHz | P11 |

모든 버튼은 active-low입니다. 버튼 한쪽은 입력 핀에, 다른 쪽은 GND에 연결합니다. FPGA 내부 풀업이 켜져 있습니다.
