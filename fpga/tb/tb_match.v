`timescale 1ns/1ps
// Tests the match: start, timer, timeout, knockout, round wins and reset.
module tb_match;
    reg clk=0; always #5 clk=~clk;
    reg reset_n=0,clear_match=0,start_pulse=0,linked=1,hit_valid=0;
    reg [2:0] hit1=0,hit2=0;
    wire [2:0] state;
    wire [6:0] seconds;
    wire [1:0] wins1,wins2,winner;
    wire [7:0] hp1,hp2;
    wire [15:0] round_id;
    match_engine #(.CLOCK_HZ(20),.ROUND_SECONDS(99)) dut(
        clk,reset_n,clear_match,start_pulse,linked,hit_valid,hit1,hit2,
        state,seconds,hp1,hp2,wins1,wins2,round_id,winner);
    task clocks;
        input integer n;integer i;
        begin for(i=0;i<n;i=i+1) @(negedge clk);end
    endtask
    task check;
        input condition;input [511:0] message;
        begin if(condition!==1'b1) begin $display("FAIL: %0s",message);$finish;end end
    endtask
    task start_round;
        begin
            // START goes straight to FIGHT (the PC shows the countdown).
            start_pulse=1;clocks(1);start_pulse=0;
            check(state==2 && seconds==99,"START enters FIGHT with full 99 seconds");
        end
    endtask
    task hit;
        input [2:0] a,b;
        begin hit1=a;hit2=b;hit_valid=1;clocks(1);hit_valid=0;clocks(1);end
    endtask
    integer j;
    initial begin
        $dumpfile("tb_match.vcd");$dumpvars(0,tb_match);
        clocks(3);reset_n=1;clocks(1);
        check(state==0 && seconds==99 && hp1==100 && hp2==100 && wins1==0,"reset");
        start_round();
        clocks(19);check(seconds==99,"first second is not shortened by free-running tick");
        clocks(1);check(seconds==98,"first timer decrement");
        clocks(1961);check(state==3 && seconds==0 && winner==0 && wins1==0,"timeout draw");
        clocks(50);check(seconds==0,"no timer underflow");
        start_round();hit(3,4);check(hp1==98 && hp2==97,"blocked damage mapping");
        for(j=0;j<9;j=j+1) hit(0,2);
        clocks(2);check(hp2==0 && wins1==1 && state==3,"KO saturates, score increments once");
        start_round();
        for(j=0;j<9;j=j+1) hit(0,2);
        clocks(2);check(wins1==2 && state==4,"first to two wins match");
        start_round();check(wins1==0 && hp2==100,"rematch clears scores and health");
        clear_match=1;clocks(1);clear_match=0;clocks(1);
        check(state==0 && seconds==99 && wins1==0,"menu clear match");
        start_round();
        for(j=0;j<9;j=j+1) hit(2,2);
        clocks(2);check(hp1==0 && hp2==0 && winner==0 && wins1==0 && wins2==0,"simultaneous KO draw");
        $display("PASS: match start, exact timer, timeout, KO, block, trades, scores, reset");$finish;
    end
    initial begin #1000000;$display("FAIL: match timeout");$finish;end
endmodule
