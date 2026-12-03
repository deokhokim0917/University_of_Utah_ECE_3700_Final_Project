// Status sender: copies the 27-byte status, sends it, then sends its CRC-8.
module status_tx #(parameter integer CLOCK_HZ=50000000, BAUD=115200)(
    input wire clk,reset_n,request,
    input wire [215:0] payload,
    output wire tx
);
    reg [215:0] saved;
    reg [7:0] crc,tx_data;
    reg [5:0] index;
    reg [1:0] state;
    reg tx_start;
    wire busy,done;
    wire [5:0] safe_index=index<27 ? index : 6'd0;
    wire [7:0] selected=saved[215-safe_index*8 -: 8];
    function [7:0] crc_byte;
        input [7:0] old_crc,value;
        reg [7:0] c;
        integer j;
        begin
            c=old_crc^value;
            for(j=0;j<8;j=j+1) c=c[7] ? (c<<1)^8'h07 : c<<1;
            crc_byte=c;
        end
    endfunction
    uart_tx #(.CLOCK_HZ(CLOCK_HZ),.BAUD(BAUD)) uart(
        .clk(clk),.reset_n(reset_n),.start(tx_start),.data(tx_data),.tx(tx),.busy(busy),.done(done));
    always @(posedge clk or negedge reset_n) begin
        if(!reset_n) begin
            saved<=0;crc<=0;tx_data<=0;index<=0;state<=0;tx_start<=0;
        end else begin
            tx_start<=0;
            case(state)
                0: if(request) begin saved<=payload;index<=0;crc<=0;state<=1;end
                1: if(!busy) begin
                    tx_data<=index==27 ? crc : selected;
                    if(index<27) crc<=crc_byte(crc,selected);
                    tx_start<=1;state<=2;
                end
                2: if(done) begin
                    if(index==27) state<=0;
                    else begin index<=index+1'b1;state<=1;end
                end
                default: state<=0;
            endcase
        end
    end
endmodule
