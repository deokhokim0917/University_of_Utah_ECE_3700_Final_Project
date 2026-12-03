`timescale 1ns/1ps
// Tests debounce (bouncing switch, press and release) and the UART with all 256 byte values.
module tb_io;
    reg clk=0;always #5 clk=~clk;
    reg reset_n=0,switch_n=1,start=0;
    reg [7:0] tx_data=0;
    wire pressed,tx,busy,done,valid;
    wire [7:0] rx_data;
    debounce #(.COUNT_MAX(4)) db(clk,reset_n,switch_n,pressed);
    uart_tx #(.CLOCK_HZ(10000),.BAUD(1000)) sender(clk,reset_n,start,tx_data,tx,busy,done);
    uart_rx #(.CLOCK_HZ(10000),.BAUD(1000)) receiver(clk,reset_n,tx,rx_data,valid);
    task check;
        input condition;input [511:0] message;
        begin if(condition!==1'b1)begin $display("FAIL: %0s",message);$finish;end end
    endtask
    integer i;
    initial begin
        $dumpfile("tb_io.vcd");$dumpvars(0,tb_io);
        repeat(3)@(negedge clk);reset_n=1;
        switch_n=0;repeat(2)@(negedge clk);switch_n=1;
        repeat(8)@(negedge clk);check(!pressed,"bounce suppressed");
        switch_n=0;repeat(8)@(negedge clk);check(pressed,"stable press");
        switch_n=1;repeat(8)@(negedge clk);check(!pressed,"stable release");
        for(i=0;i<256;i=i+1)begin
            @(negedge clk);tx_data=i;start=1;@(negedge clk);start=0;
            wait(valid);#1;check(rx_data==tx_data,"UART loopback all byte values");
            wait(!busy);repeat(4)@(negedge clk);
        end
        $display("PASS: debounce bounce/press/release and UART all 256 bytes");$finish;
    end
    initial begin #1000000;$display("FAIL: IO timeout");$finish;end
endmodule
