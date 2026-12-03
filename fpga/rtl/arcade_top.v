// Actual pins on the board
module arcade_top(
    input wire MAX10_CLK1_50,
    input wire [1:0] KEY,
    input wire [9:0] SW,
    input wire [6:0] P1_N,P2_N,
    input wire START_N,MENU_N,UART_RX_3V3,
    input wire P2_SPECIAL_N,           
    input wire P1_HOME_N,              
    input wire P2_HOME_N,              
    output wire UART_TX_3V3,
    output wire [9:0] LEDR,
    output wire [6:0] HEX0,HEX1,HEX2,HEX3,HEX4,HEX5
);
    // Power-up reset; KEY0 is reserved for BACK.
    reg [1:0] reset_pipe=0;
    always @(posedge MAX10_CLK1_50)
        reset_pipe <= {reset_pipe[0],1'b1};
		  
		  
    // This is for testing purpose. choose between switches or the pins
    wire [6:0] selected_p1_n = SW[9] ? ~SW[6:0] : P1_N;
    wire selected_start_n = SW[9] ? ~SW[7] : START_N;
	 
	 
    // HOME buttons on each joystick do the same as KEY0 (BACK to menu).
    // All three are active-low, so AND = "any one pressed".
    wire back_any_n = KEY[0] & P1_HOME_N & P2_HOME_N;
    arcade_system system_inst(
        .clk(MAX10_CLK1_50),.reset_n(reset_pipe[1]),.back_n(back_any_n),.menu_n(MENU_N),
        .p1_n({selected_start_n & KEY[1],selected_p1_n}),.p2_n({P2_SPECIAL_N,P2_N}),.rx(UART_RX_3V3),.tx(UART_TX_3V3),
        .leds(LEDR),.hex0(HEX0),.hex1(HEX1),.hex2(HEX2),.hex3(HEX3),.hex4(HEX4),.hex5(HEX5));
endmodule
