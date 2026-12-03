module arcade_system #(
    parameter integer CLOCK_HZ=50000000, BAUD=115200,
    parameter integer DEBOUNCE_CYCLES=250000, ROUND_SECONDS=99
)(
    input wire clk,reset_n,menu_n,
    input wire [7:0] p1_n,p2_n,
    input wire rx,
    output wire tx,
    output wire [9:0] leds,
    output wire [6:0] hex0,hex1,hex2,hex3,hex4,hex5,
    input wire back_n
);

	// Debounce
    wire [7:0] p1,p2;
    wire menu_level,back_level;
    debounce #(.COUNT_MAX(DEBOUNCE_CYCLES)) back_filter(clk,reset_n,back_n,back_level);
    reg menu_prev;
    reg [7:0] prev1,prev2;
    reg [7:0] e10,e11,e12,e20,e21,e22;
    arcade_input #(.DEBOUNCE_CYCLES(DEBOUNCE_CYCLES)) in1(clk,reset_n,p1_n,p1);
    arcade_input #(.DEBOUNCE_CYCLES(DEBOUNCE_CYCLES)) in2(clk,reset_n,p2_n,p2);
    debounce #(.COUNT_MAX(DEBOUNCE_CYCLES)) menu_filter(clk,reset_n,menu_n,menu_level);
    always @(posedge clk or negedge reset_n) begin
        if(!reset_n) begin
            menu_prev<=0;prev1<=0;prev2<=0;
            e10<=0;e11<=0;e12<=0;e20<=0;e21<=0;e22<=0;
        end else begin
            menu_prev<=menu_level;prev1<=p1;prev2<=p2;
            if(p1[0]&&!prev1[0]) e10<=e10+1'b1;
            if(p1[4]&&!prev1[4]) e11<=e11+1'b1;
            if(p1[5]&&!prev1[5]) e12<=e12+1'b1;
            if(p2[0]&&!prev2[0]) e20<=e20+1'b1;
            if(p2[4]&&!prev2[4]) e21<=e21+1'b1;
            if(p2[5]&&!prev2[5]) e22<=e22+1'b1;
        end
    end
	 
	 //Tetris stop_watch connect
    wire byte_valid,cmd_valid,linked,link_clear,hit_valid;
    // Unified game selection: both Python games share one FPGA bitstream.
    // HELLO arg1=1 selects Tetris; existing Street Fight HELLO arg1=0 selects fight.
    // HEARTBEAT arg1 bit0 is Tetris run/pause; arg2 is the restart epoch.
    reg mode_tetris;
    reg tetris_running;
    reg [7:0] tetris_epoch;
    reg tetris_restart;
    wire [6:0] tetris_minutes;
    wire [5:0] tetris_seconds;
    // Both players use all eight bitmap bits. In fighting, bit 6 is SKILL and
    // bit 7 is SPECIAL (P1: JP1-7 / KEY1 / SW7). In Tetris P1 bit 7 is PAUSE.
    tetris_stopwatch #(.CLOCK_HZ(CLOCK_HZ)) stopwatch(
        .clk(clk), .reset_n(reset_n),
        .clear(link_clear || tetris_restart),
        .run(linked && mode_tetris && tetris_running),
        .minutes(tetris_minutes), .seconds(tetris_seconds)
    );
	 
	 // UART
    wire [7:0] rx_byte,opcode,arg1,arg2;
    wire [15:0] cmd_session,cmd_seq,cmd_round,session,ack,round_id;
    wire [2:0] hit1,hit2,state;
    wire [6:0] seconds;
    wire [7:0] hp1,hp2;
    wire [1:0] wins1,wins2,winner;
    uart_rx #(.CLOCK_HZ(CLOCK_HZ),.BAUD(BAUD)) receiver(clk,reset_n,rx,rx_byte,byte_valid);
    command_rx parser(clk,reset_n,byte_valid,rx_byte,cmd_valid,opcode,arg1,arg2,cmd_session,cmd_seq,cmd_round);
    link_control #(.CLOCK_HZ(CLOCK_HZ)) link(
        clk,reset_n,cmd_valid,opcode,arg1,arg2,cmd_session,cmd_seq,cmd_round,round_id,
        session,ack,linked,link_clear,hit_valid,hit1,hit2);
    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            mode_tetris <= 0;
            tetris_running <= 0;
            tetris_epoch <= 0;
            tetris_restart <= 0;
        end else begin
            tetris_restart <= 0;
            if (link_clear) begin
                tetris_running <= 0;
                tetris_epoch <= 0;
            end
            // A newly connected host chooses the mode. Do not add a SW9 pin.
            if (cmd_valid && opcode == 8'd1 && cmd_session != 0 &&
                (!linked || cmd_session != session)) begin
                mode_tetris <= (arg1 == 8'd1);
                tetris_running <= 0;
                tetris_epoch <= 0;
                tetris_restart <= 1;
            end
            if (cmd_valid && opcode == 8'd2 && cmd_session == session &&
                linked && mode_tetris) begin
                tetris_running <= arg1[0];
                if (arg2 != tetris_epoch) begin
                    tetris_epoch <= arg2;
                    tetris_restart <= 1;
                end
            end
        end
    end
	 
	 
	 // match_engine connect
    // Dedicated UART command starts each fighting round on the game screen.
    // Avoid starting a match when HELLO connects while the user is still in menus.
    // command_rx already CRC-validates this packet; the round ID prevents stale starts.
    wire fight_start_command = cmd_valid && opcode == 8'd4 && linked && !mode_tetris &&
                               cmd_session == session && cmd_round == round_id;
    match_engine #(.CLOCK_HZ(CLOCK_HZ),.ROUND_SECONDS(ROUND_SECONDS)) engine(
        .clk(clk),.reset_n(reset_n),.clear_match(link_clear || (menu_level&&!menu_prev)),
        .start_pulse(fight_start_command),.linked(linked && !mode_tetris),
        .hit_valid(hit_valid && !mode_tetris),.hit1(hit1),.hit2(hit2),.state(state),.seconds(seconds),
        .hp1(hp1),.hp2(hp2),.wins1(wins1),.wins2(wins2),
        .round_id(round_id),.winner(winner));
    
	 // UART
	 reg [31:0] report_count;
    reg [7:0] frame;
    wire report=(report_count==CLOCK_HZ/100-1);
    always @(posedge clk or negedge reset_n) begin
        if(!reset_n) begin report_count<=0;frame<=0;end
        else if(report) begin report_count<=0;frame<=frame+1'b1;end
        else report_count<=report_count+1'b1;
    end
    // Same 28-byte frame and CRC for both games. In Tetris mode:
    // status.state=5, status.seconds=stopwatch seconds, status.hp1=minutes,
    // status.mask1[7]=Fighting SPECIAL or Tetris PAUSE; p1[6]=Fighting SKILL.
    wire [2:0] report_state = mode_tetris ? 3'd5 : state;
    wire [6:0] report_seconds = mode_tetris ? {1'b0,tetris_seconds} : seconds;
    wire [7:0] report_hp1 = mode_tetris ? {1'b0,tetris_minutes} : hp1;
    wire [215:0] payload={8'ha5,8'h5a,8'h01,frame,
        session[7:0],session[15:8],ack[7:0],ack[15:8],round_id[7:0],round_id[15:8],
        // 8'b0 below = countdown byte, always 0 (the PC shows the countdown).
        5'b0,report_state,1'b0,report_seconds,8'b0,report_hp1,hp2,
        6'b0,wins1,6'b0,wins2,
        p1,p2,e10,e11,e12,e20,e21,e22,6'b0,back_level,linked,6'b0,winner};
    status_tx #(.CLOCK_HZ(CLOCK_HZ),.BAUD(BAUD)) status(clk,reset_n,report,payload,tx);

    // 7-segment shows TIME ONLY (2026-12-01).
    // Street Fighter: HEX1:HEX0 = 99 s round timer; HEX5..HEX2 blank.
    // Tetris:         HEX3:HEX2 = play-time minutes, HEX1:HEX0 = seconds; HEX5:HEX4 blank.
    wire [6:0] display_time = mode_tetris ? {1'b0,tetris_seconds} : seconds;
    wire [3:0] d0=display_time%10,d1=display_time/10;
    wire [3:0] d2=tetris_minutes%10,d3=tetris_minutes/10;
    wire [6:0] minutes_hex2, minutes_hex3;
    seven_segment h0(d0,hex0);seven_segment h1(d1,hex1);
    seven_segment h2(d2,minutes_hex2);seven_segment h3(d3,minutes_hex3);
    assign hex2 = mode_tetris ? minutes_hex2 : 7'b1111111;
    assign hex3 = mode_tetris ? minutes_hex3 : 7'b1111111;
    assign hex4 = 7'b1111111;
    assign hex5 = 7'b1111111;
    assign leds = mode_tetris ? {linked,1'b1,p1} :
        {linked,state==2,p2[5:4],p1[5:0]};

endmodule
