// Round timer: counts down once per second from ROUND_SECONDS while a round is active.
module game_timer #(
    parameter integer ROUND_SECONDS = 60
)(
    input wire clk,
    input wire reset_n,
    input wire round_start,
    input wire fight_active,
    input wire tick_1hz,
    output reg [6:0] seconds,
    output wire timeout
);
    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) seconds <= ROUND_SECONDS;
        else if (round_start) seconds <= ROUND_SECONDS;
        else if (fight_active && tick_1hz && seconds != 0)
            seconds <= seconds - 1'b1;
    end
    assign timeout = (seconds == 0);
endmodule
