`timescale 1ns/1ps
// Stopwatch test. One 'second' is shortened to 5 clocks to keep the test fast.
module tb_tetris_stopwatch;
    reg clk=0;
    always #5 clk=~clk;
    reg reset_n=0,clear=0,run=0;
    wire [6:0] minutes;
    wire [5:0] seconds;
    tetris_stopwatch #(.CLOCK_HZ(5)) dut(clk,reset_n,clear,run,minutes,seconds);
    task clocks;
        input integer n;
        integer i;
        begin for(i=0;i<n;i=i+1) @(negedge clk); end
    endtask
    task check;
        input condition;
        input [511:0] message;
        begin if(condition!==1'b1) begin
            $display("FAIL: %0s",message);$finish;
        end end
    endtask
    initial begin
        clocks(2);reset_n=1;run=1;
        clocks(5);check(seconds==1 && minutes==0,"one second elapsed");
        run=0;clocks(15);check(seconds==1,"paused timer holds");
        run=1;clocks(10);check(seconds==3,"resume counts");
        clear=1;clocks(1);clear=0;
        check(seconds==0 && minutes==0,"epoch/reset clears display");
        run=1;clocks(5);check(seconds==1,"restart runs from zero");
        $display("PASS: Tetris stopwatch run, pause, resume and reset");$finish;
    end
endmodule
