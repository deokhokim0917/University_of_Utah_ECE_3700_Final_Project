// First player to two round wins wins the match. Ties add no win.
module scoreboard (
    input wire clk,
    input wire reset_n,
    input wire new_match,
    input wire round_end,
	 // remaining health
    input wire [7:0] p1_health,
    input wire [7:0] p2_health,
	 
	 // # of wins
    output reg [1:0] p1_wins,
    output reg [1:0] p2_wins,
	 
	 // 1 when # of wins is 2
    output wire match_done
);
    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) 
		  begin
            p1_wins <= 0;
            p2_wins <= 0;
        end
		  else if (new_match)
		  begin
            p1_wins <= 0;
            p2_wins <= 0;
        end
		  else if (round_end)
		  begin
            if (p1_health > p2_health && p1_wins < 2)
                p1_wins <= p1_wins + 1'b1;
            else if (p2_health > p1_health && p2_wins < 2)
                p2_wins <= p2_wins + 1'b1;
        end
    end
    assign match_done = (p1_wins == 2 || p2_wins == 2);
endmodule
