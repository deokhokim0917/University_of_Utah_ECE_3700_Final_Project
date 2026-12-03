// DE10-Lite seven-segment display: active LOW, bit order gfedcba.
module seven_segment (
    input wire [3:0] digit,
    output reg [6:0] segments_n
);
    always @(*) begin
        case (digit)
            4'd0: segments_n=7'b1000000;
            4'd1: segments_n=7'b1111001;
            4'd2: segments_n=7'b0100100;
            4'd3: segments_n=7'b0110000;
            4'd4: segments_n=7'b0011001;
            4'd5: segments_n=7'b0010010;
            4'd6: segments_n=7'b0000010;
            4'd7: segments_n=7'b1111000;
            4'd8: segments_n=7'b0000000;
            4'd9: segments_n=7'b0010000;
            default: segments_n=7'b1111111;
        endcase
    end
endmodule
