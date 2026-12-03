`timescale 1ns/1ps
// P2 buttons through the real arcade_top: P2_N[6:0] + P2_SPECIAL_N -> debounced p2 bits -> status payload mask2.
module tb_p2_input;
    reg clk=0; always #10 clk=~clk;
    reg [1:0] KEY=2'b11; reg [9:0] SW=0;
    reg [6:0] P1_N=7'h7f, P2_N=7'h7f;
    reg START_N=1, MENU_N=1, RX=1, P2_SPECIAL_N=1, P1_HOME_N=1, P2_HOME_N=1;
    wire TX; wire [9:0] LEDR; wire [6:0] H0,H1,H2,H3,H4,H5;
    arcade_top dut(.MAX10_CLK1_50(clk),.KEY(KEY),.SW(SW),.P1_N(P1_N),.P2_N(P2_N),
        .START_N(START_N),.MENU_N(MENU_N),.UART_RX_3V3(RX),.P2_SPECIAL_N(P2_SPECIAL_N),.P1_HOME_N(P1_HOME_N),.P2_HOME_N(P2_HOME_N),
        .UART_TX_3V3(TX),.LEDR(LEDR),.HEX0(H0),.HEX1(H1),.HEX2(H2),.HEX3(H3),.HEX4(H4),.HEX5(H5));
    defparam dut.system_inst.DEBOUNCE_CYCLES = 4;
    integer errors=0;
    task expect2; input [7:0] want; input [255:0] what;
        begin repeat(20) @(posedge clk);
            if (dut.system_inst.p2 !== want || dut.system_inst.payload[71:64] !== want) begin
                $display("FAIL %0s: p2=%b payload.mask2=%b want=%b", what, dut.system_inst.p2, dut.system_inst.payload[71:64], want); errors=errors+1;
            end else $display("ok   %0s: mask2=%b", what, want);
        end endtask
    initial begin
        repeat(5) @(posedge clk);
        expect2(8'b0000_0000, "idle");
        P2_N[0]=0;            expect2(8'b0000_0001, "P2 UP");
        P2_N[0]=1; P2_N[4]=0; expect2(8'b0001_0000, "P2 PUNCH");
        P2_N[4]=1; P2_N[6]=0; expect2(8'b0100_0000, "P2 SKILL");
        P2_N[6]=1; P2_SPECIAL_N=0; expect2(8'b1000_0000, "P2 SPECIAL (new pin)");
        P2_SPECIAL_N=1; P2_N[3]=0; P2_N[5]=0; expect2(8'b0010_1000, "P2 RIGHT+KICK");
        P2_N=7'h7f;           expect2(8'b0000_0000, "released");
        if (dut.system_inst.p1 !== 0) begin $display("FAIL: P1 changed by P2 inputs"); errors=errors+1; end
        // P1 SPECIAL now travels as P1 bit 7 (JP1-7 START_N or KEY1), through P1's own 8th filter.
        START_N=0; repeat(20) @(posedge clk);
        if (dut.system_inst.p1 !== 8'h80 || dut.system_inst.payload[79:72] !== 8'h80) begin
            $display("FAIL P1 SPECIAL (JP1-7): p1=%b", dut.system_inst.p1); errors=errors+1; end
        else $display("ok   P1 SPECIAL (JP1-7): mask1=10000000");
        START_N=1; KEY[1]=0; repeat(20) @(posedge clk);
        if (dut.system_inst.p1 !== 8'h80) begin $display("FAIL P1 SPECIAL (KEY1)"); errors=errors+1; end
        else $display("ok   P1 SPECIAL (KEY1): mask1=10000000");
        KEY[1]=1; repeat(20) @(posedge clk);
        if (dut.system_inst.p1 !== 0) begin $display("FAIL P1 release"); errors=errors+1; end
        // HOME buttons (JP1-22 / JP1-23) act like KEY0: status back bit = payload[9].
        if (dut.system_inst.payload[9] !== 1'b0) begin $display("FAIL back idle"); errors=errors+1; end
        P1_HOME_N=0; repeat(20) @(posedge clk);
        if (dut.system_inst.payload[9] !== 1'b1) begin $display("FAIL P1 HOME -> back"); errors=errors+1; end
        else $display("ok   P1 HOME -> back");
        P1_HOME_N=1; repeat(20) @(posedge clk);
        if (dut.system_inst.payload[9] !== 1'b0) begin $display("FAIL P1 HOME release"); errors=errors+1; end
        P2_HOME_N=0; repeat(20) @(posedge clk);
        if (dut.system_inst.payload[9] !== 1'b1) begin $display("FAIL P2 HOME -> back"); errors=errors+1; end
        else $display("ok   P2 HOME -> back");
        P2_HOME_N=1; KEY[0]=0; repeat(20) @(posedge clk);
        if (dut.system_inst.payload[9] !== 1'b1) begin $display("FAIL KEY0 -> back"); errors=errors+1; end
        else $display("ok   KEY0 -> back");
        KEY[0]=1; repeat(20) @(posedge clk);
        if (dut.system_inst.payload[9] !== 1'b0 || dut.system_inst.p1 !== 0 || dut.system_inst.p2 !== 0) begin
            $display("FAIL HOME release / HOME leaked into p1/p2"); errors=errors+1; end
        if (errors==0) $display("PASS: all P2 buttons, P1 SPECIAL and both HOME buttons reach the status frame"); else $display("FAILED: %0d", errors);
        $finish;
    end
endmodule
