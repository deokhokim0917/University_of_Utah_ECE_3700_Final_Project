// Session handshake, 500 ms watchdog and exactly-once hit command acceptance.
module link_control #(parameter integer CLOCK_HZ=50000000)(
    input wire clk,reset_n,cmd_valid,
    input wire [7:0] opcode,arg1,arg2,
    input wire [15:0] cmd_session,cmd_seq,cmd_round,current_round,
    output reg [15:0] session,ack,
    output reg linked,clear_match,hit_valid,
    output reg [2:0] hit1,hit2
);
    reg configured;
    reg [31:0] watchdog;
    wire hello=cmd_valid && opcode==1 && cmd_session!=0;
    wire heartbeat=cmd_valid && opcode==2 && configured && cmd_session==session;
    wire [15:0] next_seq=ack+16'd1;
    always @(posedge clk or negedge reset_n) begin
        if(!reset_n) begin
            session<=0;ack<=0;configured<=0;linked<=0;clear_match<=0;
            hit_valid<=0;hit1<=0;hit2<=0;watchdog<=0;
        end else begin
            clear_match<=0;hit_valid<=0;
            if(hello) begin
                linked<=1;watchdog<=0;
                if(!configured || cmd_session!=session) begin
                    configured<=1;session<=cmd_session;ack<=0;clear_match<=1;
                end
            end else if(heartbeat) begin
                linked<=1;watchdog<=0;
            end else if(linked) begin
                if(watchdog>=CLOCK_HZ/2-1) begin
                    linked<=0;watchdog<=0;clear_match<=1;
                end else watchdog<=watchdog+1'b1;
            end
            if(cmd_valid && opcode==3 && configured && cmd_session==session && cmd_seq==next_seq) begin
                // Acknowledge stale/invalid events, but do not apply them.
                // This lets the host drain a command from the preceding round.
                ack<=cmd_seq;
                if(linked && watchdog<CLOCK_HZ/2-1 && cmd_round==current_round && arg1<=4 && arg2<=4) begin
                    hit_valid<=1;hit1<=arg1[2:0];hit2<=arg2[2:0];
                end
            end
        end
    end
endmodule
