create_clock -name clk50 -period 20.000 [get_ports {MAX10_CLK1_50}]
derive_clock_uncertainty
# Only asynchronous board inputs are excepted; internal synchronous paths remain timed.
set_false_path -from [get_ports {KEY[*] SW[*] P1_N[*] P2_N[*] P2_SPECIAL_N START_N MENU_N UART_RX_3V3}]
# LEDs/HEX have no external sampling clock. UART timing is set by the RTL divider.
set_false_path -to [get_ports {LEDR[*] HEX0[*] HEX1[*] HEX2[*] HEX3[*] HEX4[*] HEX5[*] UART_TX_3V3}]
