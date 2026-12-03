`timescale 1ns/1ps
// Tests the link: CRC checks, repeated or late hits, and the connection timeout.
module tb_link;
    reg clk=0;always #5 clk=~clk;
    reg reset_n=0,byte_valid=0;
    reg [7:0] data=0;
    wire valid,linked,clear_match,hit_valid;
    wire [7:0] opcode,arg1,arg2;
    wire [15:0] session,seq,round_id,active_session,ack;
    wire [2:0] h1,h2;
    reg [15:0] current_round=7;
    integer hits=0,clears=0;
    command_rx parser(clk,reset_n,byte_valid,data,valid,opcode,arg1,arg2,session,seq,round_id);
    link_control #(.CLOCK_HZ(1000)) dut(clk,reset_n,valid,opcode,arg1,arg2,session,seq,round_id,
        current_round,active_session,ack,linked,clear_match,hit_valid,h1,h2);
    always @(posedge clk) begin
        if(hit_valid) hits=hits+1;
        if(clear_match) clears=clears+1;
    end
    function [7:0] crc_byte;
        input [7:0] c0,b;reg [7:0] c;integer i;
        begin c=c0^b;for(i=0;i<8;i=i+1)c=c[7]?(c<<1)^8'h07:c<<1;crc_byte=c;end
    endfunction
    task send;
        input [7:0] b;
        begin @(negedge clk);data=b;byte_valid=1;@(negedge clk);byte_valid=0;end
    endtask
    task packet;
        input [7:0] op;input [15:0] sn,rnd;input [7:0] a,b;input corrupt;
        reg [95:0] p;reg [7:0] c,v;integer i;
        begin
            p={8'hc3,8'h3c,8'h01,op,8'h34,8'h12,sn[7:0],sn[15:8],rnd[7:0],rnd[15:8],a,b};c=0;
            for(i=11;i>=0;i=i-1)begin v=p[i*8 +: 8];c=crc_byte(c,v);send(v);end
            send(c ^ {7'b0,corrupt});repeat(4)@(negedge clk);
        end
    endtask
    task check;
        input condition;input [511:0] message;
        begin if(condition!==1'b1)begin $display("FAIL: %0s",message);$finish;end end
    endtask
    initial begin
        $dumpfile("tb_link.vcd");$dumpvars(0,tb_link);
        repeat(3)@(negedge clk);reset_n=1;
        send(8'hff);send(8'hc3);send(8'h01);
        packet(1,0,0,0,0,0);check(linked && active_session==16'h1234 && clears==1,"HELLO");
        packet(1,0,0,0,0,0);check(clears==1,"duplicate HELLO idempotent");
        packet(3,1,7,1,2,1);check(hits==0 && ack==0,"CRC rejects corrupted hit");
        packet(3,1,7,1,2,0);check(hits==1 && ack==1 && h1==1 && h2==2,"valid simultaneous hit");
        packet(3,1,7,1,2,0);check(hits==1,"duplicate sequence not applied twice");
        packet(3,3,7,0,1,0);check(ack==1,"out of order rejected");
        packet(3,2,6,0,1,0);check(ack==2 && hits==1,"stale round drained without damage");
        packet(3,3,7,5,0,0);check(ack==3 && hits==1,"invalid damage code drained");
        packet(2,0,0,0,0,0);check(linked,"heartbeat");
        repeat(510)@(negedge clk);check(!linked && clears==2,"watchdog clears match");
        packet(3,4,7,1,0,0);check(hits==1 && ack==4,"disconnected hit ignored");
        packet(2,0,0,0,0,0);check(linked,"heartbeat restores link");
        $display("PASS: CRC, framing recovery, session, duplicate/stale hits, watchdog");$finish;
    end
    initial begin #200000;$display("FAIL: link timeout");$finish;end
endmodule
