// 8N1 UART transmitter, no parity. 115200 baud at 50 MHz => 434 clocks/bit.
module uart_tx #(
    parameter integer CLOCK_HZ=50000000,
    parameter integer BAUD=115200
)(
    input wire clk,
    input wire reset_n,
    input wire start,
    input wire [7:0] data,
    output reg tx,
    output reg busy,
    output reg done
);
    localparam integer CLKS_PER_BIT=(CLOCK_HZ/BAUD < 2) ? 2 : CLOCK_HZ/BAUD;
    localparam IDLE=2'd0, START_BIT=2'd1, DATA_BITS=2'd2, STOP_BIT=2'd3;
    reg [1:0] state;
    reg [31:0] count;
    reg [2:0] bit_index;
    reg [7:0] data_latched;
    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state<=IDLE; count<=0; bit_index<=0;
            data_latched<=0; tx<=1; busy<=0; done<=0;
        end else begin
            done<=0;
            case (state)
                IDLE: begin
                    tx<=1; busy<=0; count<=0;
                    if (start) begin
                        data_latched<=data; busy<=1; tx<=0; state<=START_BIT;
                    end
                end
                START_BIT: begin
                    if (count == CLKS_PER_BIT-1) begin
                        count<=0; bit_index<=0; tx<=data_latched[0]; state<=DATA_BITS;
                    end else count<=count+1'b1;
                end
                DATA_BITS: begin
                    if (count == CLKS_PER_BIT-1) begin
                        count<=0;
                        if (bit_index == 7) begin tx<=1; state<=STOP_BIT; end
                        else begin bit_index<=bit_index+1'b1; tx<=data_latched[bit_index+1'b1]; end
                    end else count<=count+1'b1;
                end
                STOP_BIT: begin
                    if (count == CLKS_PER_BIT-1) begin
                        count<=0; busy<=0; done<=1; state<=IDLE;
                    end else count<=count+1'b1;
                end
                default: state<=IDLE;
            endcase
        end
    end
endmodule
