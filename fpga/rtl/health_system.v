// Health: both players start each round at 100 and lose health when hit (never below 0).
module health_system (
    input wire clk,
    input wire reset_n,
	 
	 // resets both players to 100 health
    input wire round_start,
	 
	 // high while a round is being played
    input wire fight_active,
	 
	 // a hit landed on each player
    input wire p1_hit,
    input wire p2_hit,
	 
	 // damage for each hit
    input wire [7:0] p1_damage,
    input wire [7:0] p2_damage,
	 
	 // current health
    output reg [7:0] p1_health,
    output reg [7:0] p2_health,
	 
	 // health reached zero
    output wire p1_ko,
    output wire p2_ko
);
    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) 
		  begin
            p1_health <= 8'd100;
            p2_health <= 8'd100;
        end
		  else if (round_start)
		  begin
            p1_health <= 8'd100;
            p2_health <= 8'd100;
        end
		  else if (fight_active)
		  begin
            if (p1_hit)
                p1_health <= (p1_damage >= p1_health) ? 8'd0 : p1_health - p1_damage;
            if (p2_hit)
                p2_health <= (p2_damage >= p2_health) ? 8'd0 : p2_health - p2_damage;
        end
    end
    assign p1_ko = (p1_health == 0);
    assign p2_ko = (p2_health == 0);
endmodule
