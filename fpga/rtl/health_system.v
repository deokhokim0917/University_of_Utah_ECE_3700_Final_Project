module health_system (
    input wire clk,
    input wire reset_n,
	 
	 // round_start signal
    input wire round_start,
	 
	 // In fight signal
    input wire fight_active,
	 
	 // got hit signal
    input wire p1_hit,
    input wire p2_hit,
	 
	 // amount of damage they get hit
    input wire [7:0] p1_damage,
    input wire [7:0] p2_damage,
	 
	 // health
    output reg [7:0] p1_health,
    output reg [7:0] p2_health,
	 
	 //ko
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
