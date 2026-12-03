// Tetris stopwatch. Runs only when the host sends HEARTBEAT(run=1).
// Counts MM:SS from 00:00 to 99:59, then stays at 99:59.
// Uses the SAME 50 MHz clock as the rest of the design (no derived clock).
module tetris_stopwatch #(parameter integer CLOCK_HZ = 50000000)(
    input wire clk,
    input wire reset_n,
    input wire clear,
    input wire run,
    output reg [6:0] minutes,
    output reg [5:0] seconds
);
    reg [31:0] divider;
    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) 
		  begin
            divider <= 0;
            minutes <= 0;
            seconds <= 0;
        end
		  else if (clear)
		  begin
            divider <= 0;
            minutes <= 0;
            seconds <= 0;
        end
		  else if (run && !(minutes == 99 && seconds == 59))
		  begin
            if (divider >= CLOCK_HZ - 1) 
				begin
                divider <= 0;
                if (seconds == 59) 
					 begin
                    seconds <= 0;
                    minutes <= minutes + 1'b1;
                end
					 else
                    seconds <= seconds + 1'b1;
            end
				else
                divider <= divider + 1'b1;
        end
        // Pausing holds the fractional second, so resume continues smoothly.
    end
endmodule
