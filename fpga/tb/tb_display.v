`timescale 1ns/1ps
// 7-segment shows time only: fighting = 99 s timer on HEX1:HEX0 (rest blank); Tetris = MM:SS.
module tb_display;
    reg clk=0; always #10 clk=~clk;
    reg [1:0] KEY=2'b11; reg [9:0] SW=0;
    wire TX; wire [9:0] LEDR; wire [6:0] H0,H1,H2,H3,H4,H5;
    arcade_top dut(.MAX10_CLK1_50(clk),.KEY(KEY),.SW(SW),.P1_N(7'h7f),.P2_N(7'h7f),
        .START_N(1'b1),.MENU_N(1'b1),.UART_RX_3V3(1'b1),.P2_SPECIAL_N(1'b1),.P1_HOME_N(1'b1),.P2_HOME_N(1'b1),
        .UART_TX_3V3(TX),.LEDR(LEDR),.HEX0(H0),.HEX1(H1),.HEX2(H2),.HEX3(H3),.HEX4(H4),.HEX5(H5));
    localparam OFF=7'b1111111;
    function [6:0] seg; input [3:0] d;
        case(d) 0:seg=7'b1000000; 1:seg=7'b1111001; 2:seg=7'b0100100; 3:seg=7'b0110000; 4:seg=7'b0011001;
                5:seg=7'b0010010; 6:seg=7'b0000010; 7:seg=7'b1111000; 8:seg=7'b0000000; 9:seg=7'b0010000; default:seg=OFF; endcase
    endfunction
    integer errors=0;
    task show; input [6:0] h5,h4,h3,h2,h1,h0; input [511:0] what;
        begin #1;
            if ({H5,H4,H3,H2,H1,H0} !== {h5,h4,h3,h2,h1,h0}) begin
                $display("FAIL %0s: got %b %b %b %b %b %b", what, H5,H4,H3,H2,H1,H0); errors=errors+1;
            end else $display("ok   %0s", what);
        end endtask
    initial begin
        repeat(5) @(posedge clk);
        // Fighting mode after reset: round timer 99, HP is 100 / wins 0 internally but NOT shown.
        show(OFF,OFF,OFF,OFF,seg(9),seg(9), "fighting: only 99 on HEX1:HEX0");
        force dut.system_inst.engine.timer.seconds = 7'd7;
        show(OFF,OFF,OFF,OFF,seg(0),seg(7), "fighting: 07 seconds left");
        force dut.system_inst.engine.health.p1_health = 8'd45;
        show(OFF,OFF,OFF,OFF,seg(0),seg(7), "fighting: HP change does not appear");
        release dut.system_inst.engine.timer.seconds; release dut.system_inst.engine.health.p1_health;
        // Tetris mode: 12:34
        force dut.system_inst.mode_tetris = 1'b1;
        force dut.system_inst.stopwatch.minutes = 7'd12;
        force dut.system_inst.stopwatch.seconds = 6'd34;
        show(OFF,OFF,seg(1),seg(2),seg(3),seg(4), "tetris: 12:34 on HEX3..HEX0");
        if (errors==0) $display("PASS: 7-segment shows time only"); else $display("FAILED: %0d", errors);
        $finish;
    end
endmodule
