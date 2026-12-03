# 시작하기 — Utah Arcade 통합 프로젝트

## 이 ZIP에서 달라진 점

- **Quartus 프로젝트는 하나만 사용:** `fpga/quartus/utah_arcade.qpf`
- 게임은 Tetris (`tetris/game.py`)와 Street Fight 계열 2종 (`game1`, `game2`)으로 분리.
- `arcade_input.v`와 `debounce.v`를 공유. Tetris용 UART 파일을 따로 컴파일하지 않음.
- UART 통신은 둘 다 동일한 형식(CRC 포함 28바이트 상태, 13바이트 명령)을 사용.
- 게임 실행 시 Python이 **자동으로 FPGA 게임 모드를 선택**. SW9는 게임 선택이 아니라 **내장 SW 입력 테스트 / 외부 버튼 입력 선택**.

## 먼저 컴퓨터에서 확인

PowerShell에서 ZIP을 푼 `Utah_Arcade_Final` 폴더로 이동:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe launch.py tetris
.\.venv\Scripts\python.exe launch.py fighter
.\.venv\Scripts\python.exe launch.py pocket
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Python 게임이 켜지는지 먼저 확인한 다음 FPGA와 연결하세요.

## Quartus

1. **새 폴더로 ZIP을 압축 해제**. 기존 NEON STACK / Utah Arcade 폴더는 삭제하거나 덮어쓰지 않기.
2. `fpga/quartus/utah_arcade.qpf` 열기.
3. 디바이스 `10M50DAF484C7G`, Top-level entity `arcade_top` 확인.
4. Start Compilation 실행. 오류가 나면 해당 오류부터 수정. 컴파일된 `.sof`는 `fpga/quartus/output_files/utah_arcade.sof`에 포함되어 있음.
5. Pin Planner, Timing Analyzer에서 오류·경고 확인 후 DE10-Lite에 프로그램하기.
6. SW9 ON이면 보드 내장 SW0–SW6로 입력 테스트 가능. SW7 또는 KEY1은 START/PAUSE. KEY0은 하드웨어 리셋.

## FPGA와 Python 연결

- USB-Blaster는 프로그래밍용이다. 게임 입력 UART용 COM 포트가 아니다.
- **TX와 RX가 3.3V TTL인 USB-UART 어댑터**가 별도로 필요하다. 배선은 `docs/WIRING.md` 참조.
- Arduino Uno의 5V TX를 FPGA GPIO에 직접 연결하지 말기.
- COM 포트 이름 확인 후 다음 중 하나를 실행:

```powershell
.\.venv\Scripts\python.exe launch.py tetris --port COM5
.\.venv\Scripts\python.exe launch.py fighter --mode fpga --port COM5
```

**게임 하나만 실행**하고, 게임을 종료한 후 다른 게임으로 바꾼다. 게임이 FPGA에 HELLO를 보내면 모드가 자동 전환된다.

## 7-segment 출력

| 모드 | 표시 |
|---|---|
| Tetris | `HEX3 HEX2 HEX1 HEX0` = 분 십의 자리 / 분 일의 자리 / 초 십의 자리 / 초 일의 자리. `HEX4/5` 꺼짐 |
| Street Fight | `HEX1/0`=99초 카운트다운, `HEX2/3`=체력(0–9로 간략 표시), `HEX4/5`=각 플레이어 라운드 승리 점수 |

Tetris에서는 정지/재개, 게임 오버, R로 재시작하는 이벤트가 UART를 통해 FPGA Stopwatch에 반영된다. 네트워크/시리얼 지연으로 표시 업데이트에 약간의 차이가 생길 수 있다.

## 검증 상태

- 이 환경에서 Python 자동 테스트 **51개 통과**.
- Quartus 및 FPGA 시뮬레이터, Pygame 실행, 실제 GPIO·UART 연결은 **이 환경에서 확인하지 못함**.
- 따라서 과제 제출 전에 **Quartus 컴파일과 FPGA 실물 테스트가 필수**이다. `docs/VERIFICATION.md`의 체크리스트 참고.

## 참고 문서

`docs/ECE3700_Project_Guideline_Reference.md`는 이전에 제공된 팀 프로젝트 **개발 가이드라인(계획 문서)**이며, 교수가 공식 제공한 채점 rubric으로 검증된 문서는 아니다. Arduino 대신 3.3V USB-UART 어댑터를 쓰는 것은 전기적으로 안전한 대안이지만, 과제에서 두 번째 보드를 꼭 요구하는지는 담당 교수에게 따로 확인해야 한다.
