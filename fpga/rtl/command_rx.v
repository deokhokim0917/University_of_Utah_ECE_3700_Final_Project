// Sliding 13-byte window resynchronizes after arbitrary byte insertion/loss.
// CRC is checked for a candidate beginning C3 3C 01. No blocking RX logic.
module command_rx(
    input wire clk,reset_n,byte_valid,
    input wire [7:0] data,
    output reg valid,
    output reg [7:0] opcode,arg1,arg2,
    output reg [15:0] session,sequence,round_id
);
    reg [95:0] window;
    function [7:0] crc96;
        input [95:0] bytes;
        reg [7:0] crc;
        integer i,j;
        begin
            crc=0;
            for(i=11;i>=0;i=i-1) begin
                crc=crc ^ bytes[i*8 +: 8];
                for(j=0;j<8;j=j+1)
                    crc=crc[7] ? (crc<<1)^8'h07 : crc<<1;
            end
            crc96=crc;
        end
    endfunction
    always @(posedge clk or negedge reset_n) begin
        if(!reset_n) begin
            window<=0;valid<=0;opcode<=0;session<=0;sequence<=0;round_id<=0;arg1<=0;arg2<=0;
        end else begin
            valid<=0;
            if(byte_valid) begin
                window<={window[87:0],data};
                if(window[95:72]==24'hc33c01 && crc96(window)==data) begin
                    valid<=1;opcode<=window[71:64];
                    session<={window[55:48],window[63:56]};
                    sequence<={window[39:32],window[47:40]};
                    round_id<={window[23:16],window[31:24]};
                    arg1<=window[15:8];arg2<=window[7:0];
                end
            end
        end
    end
endmodule
