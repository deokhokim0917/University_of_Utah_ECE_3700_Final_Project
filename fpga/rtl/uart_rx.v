// UART receiver (8 data bits, no parity, 1 stop bit). Samples each bit in its middle.
module uart_rx #(
    parameter integer CLOCK_HZ=50000000,
    parameter integer BAUD=115200
)(
    input wire clk,
    input wire reset_n,
    input wire rx,
    output reg [7:0] data,
    output reg valid
);
    localparam integer CLKS_PER_BIT=(CLOCK_HZ/BAUD < 2) ? 2 : CLOCK_HZ/BAUD;
    localparam IDLE=2'd0, START_BIT=2'd1, DATA_BITS=2'd2, STOP_BIT=2'd3;
    reg sync1, sync2;
    reg [1:0] state;
    reg [31:0] count;
    reg [2:0] bit_index;
    reg [7:0] shift;
    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            sync1<=1; sync2<=1; state<=IDLE;
            count<=0; bit_index<=0; shift<=0; data<=0; valid<=0;
        end else begin
            sync1<=rx; sync2<=sync1; valid<=0;
            case (state)
                IDLE: if (!sync2) begin count<=0; state<=START_BIT; end
                START_BIT: begin
                    if (count == (CLKS_PER_BIT/2)-1) begin
                        count<=0;
                        if (!sync2) begin bit_index<=0; state<=DATA_BITS; end
                        else state<=IDLE;
                    end else count<=count+1'b1;
                end
                DATA_BITS: begin
                    if (count == CLKS_PER_BIT-1) begin
                        count<=0; shift[bit_index]<=sync2;
                        if (bit_index==7) state<=STOP_BIT;
                        else bit_index<=bit_index+1'b1;
                    end else count<=count+1'b1;
                end
                STOP_BIT: begin
                    if (count == CLKS_PER_BIT-1) begin
                        count<=0; state<=IDLE;
                        if (sync2) begin data<=shift; valid<=1; end
                    end else count<=count+1'b1;
                end
                default: state<=IDLE;
            endcase
        end
    end
endmodule
