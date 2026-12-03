// Debounce: active-low switch in, clean active-high 'pressed' out.
// Two flip-flops synchronize the input; the counter waits COUNT_MAX stable cycles.
module debounce #(parameter COUNT_MAX = 500000)(
    input wire clk,
    input wire reset_n,
    input wire switch_n,
    output reg pressed
);
    reg sync_a, sync_b;
    reg [31:0] count;

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) 
		  begin
            sync_a <= 1'b1;
            sync_b <= 1'b1;
            pressed <= 1'b0;
            count <= 0;
        end
		  else
		  begin
            sync_a <= switch_n;
            sync_b <= sync_a;
            if ((~sync_b) == pressed)
                count <= 0;
            else if (count >= COUNT_MAX - 1) 
				begin
                pressed <= ~sync_b;
                count <= 0;
            end 
				else
                count <= count + 1'b1;
        end
    end
endmodule
