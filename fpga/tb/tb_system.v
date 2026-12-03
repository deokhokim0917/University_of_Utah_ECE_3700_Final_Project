`timescale 1ns/1ps
// Full system test: PC bytes -> UART -> parser -> link -> match -> status -> PC.
module tb_system;
    reg clk=0;always #5 clk=~clk;
    reg reset_n=0,menu_n=1;
    reg [7:0] p1_n=255,p2_n=255;
    reg host_start=0;reg [7:0] host_data=0;
    wire host_tx,host_busy,host_done,fpga_tx,status_valid;
    wire [7:0] status_byte;
    wire [9:0] leds;wire [6:0] h0,h1,h2,h3,h4,h5;
    arcade_system #(.CLOCK_HZ(100000),.BAUD(10000),.DEBOUNCE_CYCLES(3),.ROUND_SECONDS(2)) dut(
        clk,reset_n,menu_n,p1_n,p2_n,host_tx,fpga_tx,leds,h0,h1,h2,h3,h4,h5,1'b1);
    uart_tx #(.CLOCK_HZ(100000),.BAUD(10000)) host(clk,reset_n,host_start,host_data,host_tx,host_busy,host_done);
    uart_rx #(.CLOCK_HZ(100000),.BAUD(10000)) monitor(clk,reset_n,fpga_tx,status_byte,status_valid);
    reg [215:0] history=0;
    integer frames=0,controls_seen=0;
    function [7:0] crc_byte;
        input [7:0] c0,b;reg [7:0] c;integer i;
        begin c=c0^b;for(i=0;i<8;i=i+1)c=c[7]?(c<<1)^8'h07:c<<1;crc_byte=c;end
    endfunction
    function [7:0] crc_payload;
        input [215:0] p;reg [7:0] c;integer i;
        begin c=0;for(i=26;i>=0;i=i-1)c=crc_byte(c,p[i*8 +: 8]);crc_payload=c;end
    endfunction
    always @(posedge clk) if(status_valid) begin
        if(history[215:192]==24'ha55a01 && crc_payload(history)==status_byte)begin
            frames=frames+1;
            if(history[79:72]==8'h18)controls_seen=controls_seen+1;
            $display("FRAME %054h%02h",history,status_byte);
        end
        history<={history[207:0],status_byte};
    end
    task check;
        input condition;input [511:0] message;
        begin if(condition!==1'b1)begin $display("FAIL: %0s",message);$finish;end end
    endtask
    task clocks;
        input integer n;integer k;begin for(k=0;k<n;k=k+1)@(negedge clk);end
    endtask
    task send;
        input [7:0] b;
        begin wait(!host_busy);@(negedge clk);host_data=b;host_start=1;
            @(negedge clk);host_start=0;wait(host_done);@(negedge clk);end
    endtask
    task packet;
        input [7:0] op;input [15:0] seq,rnd;input [7:0] a,b;
        reg [95:0] p;reg [7:0] c,v;integer i;
        begin p={8'hc3,8'h3c,8'h01,op,8'h34,8'h12,seq[7:0],seq[15:8],rnd[7:0],rnd[15:8],a,b};c=0;
            for(i=11;i>=0;i=i-1)begin v=p[i*8 +: 8];c=crc_byte(c,v);send(v);end
            send(c);clocks(8);end
    endtask
    integer i;
    initial begin
        // No waveform dump here: the long test would create a very large file.
        clocks(4);reset_n=1;clocks(10);
        packet(1,0,0,0,0);check(dut.linked,"UART HELLO accepted");
        packet(2,0,0,0,0);                                   // HEARTBEAT keeps the link alive
        packet(4,0,dut.round_id,0,0);check(dut.state==2,"UART START_ROUND enters FIGHT");
        p1_n=8'he7;for(i=0;i<4;i=i+1)begin packet(2,0,0,0,0);clocks(9000);end   // hold for about 4 heartbeats
        check(leds[4:3]==2'b11,"move and punch held together");
        p1_n=255;
        packet(3,1,dut.round_id,0,2);clocks(10);check(dut.hp2==88,"wire hit command reduces health");
        packet(3,1,dut.round_id,0,2);clocks(10);check(dut.hp2==88,"wire duplicate ignored");
        check(frames>10 && controls_seen>0,"valid CRC snapshots include controller bitmap");
        clocks(51000);check(!dut.linked && dut.state==0 && dut.hp2==100,"unplug watchdog resets engine");
        $display("PASS: full serial system handshake, start, input, hit, duplicate and disconnect");$finish;
    end
    initial begin #10000000;$display("FAIL: system timeout");$finish;end
endmodule
