// New match controller; reuses the uploaded timer, health and scoreboard.
// State numbers intentionally differ from the old 7-byte protocol.
module match_engine #(
    parameter integer CLOCK_HZ=50000000,
    parameter integer ROUND_SECONDS=60
)(
    input wire clk, reset_n, clear_match, start_pulse, linked,
    input wire hit_valid,
    input wire [2:0] hit1, hit2,
    output reg [2:0] state,
    output wire [6:0] seconds,
    output wire [7:0] hp1,hp2,
    output wire [1:0] wins1,wins2,
    output reg [15:0] round_id,
    output reg [1:0] winner
);
    // State 1 was the old FPGA countdown; the 3 s countdown is now shown by the PC, so it is unused.
    localparam READY=0, FIGHT=2, ROUND_OVER=3, GAME_OVER=4;
    reg [31:0] phase;
    wire timeout,ko1,ko2,match_done;
    
	 // 6 different states, (combinational)
	 wire begin_round = linked && !clear_match && start_pulse &&
        (state==READY || (state==ROUND_OVER && !match_done) || state==GAME_OVER);
    wire reset_scores = clear_match || (begin_round && state==GAME_OVER);
    wire active = linked && state==FIGHT && !clear_match;
    wire end_round = active && (timeout || ko1 || ko2);
    wire second_tick = (phase==CLOCK_HZ-1);
    wire accept_hit = active && !end_round && hit_valid;
    
	 
	 // damage table (combinational)
	 function [7:0] damage;
        input [2:0] code;
        begin
            case(code)
                1: damage=8; 2: damage=12;
                3: damage=2; 4: damage=3;
                default: damage=0;
            endcase
        end
    endfunction
	 
	 // connecting game_timer, health_system, and scoreboard scores 
    game_timer #(.ROUND_SECONDS(ROUND_SECONDS)) timer(
        .clk(clk),.reset_n(reset_n),.round_start(clear_match || begin_round),
        .fight_active(active),.tick_1hz(second_tick),.seconds(seconds),.timeout(timeout));
    health_system health(
        .clk(clk),.reset_n(reset_n),.round_start(clear_match || begin_round),
        .fight_active(active),.p1_hit(accept_hit && hit1!=0),.p2_hit(accept_hit && hit2!=0),
        .p1_damage(damage(hit1)),.p2_damage(damage(hit2)),
        .p1_health(hp1),.p2_health(hp2),.p1_ko(ko1),.p2_ko(ko2));
    scoreboard scores(
        .clk(clk),.reset_n(reset_n),.new_match(reset_scores),.round_end(end_round),
        .p1_health(hp1),.p2_health(hp2),.p1_wins(wins1),.p2_wins(wins2),.match_done(match_done));
		  
		  
	// changing states using D flipflop
    always @(posedge clk or negedge reset_n) begin
        if(!reset_n) 
		  begin
            state<=READY; phase<=0; round_id<=0; winner<=0;
        end
		  else if(clear_match)
		  begin
            state<=READY; phase<=0; round_id<=round_id+1'b1; winner<=0;
        end 
		  else if(begin_round)
		  begin
            state<=FIGHT; phase<=0; round_id<=round_id+1'b1; winner<=0;
        end 
		  
		  else 
		  begin
            if(linked && state==FIGHT) 
				begin
                if(second_tick) phase<=0;
                else phase<=phase+1'b1;
            end 
				else phase<=0;
            case(state)
                FIGHT: if(end_round) 
					 begin
                    state<=ROUND_OVER;
                    winner<=hp1>hp2 ? 1 : hp2>hp1 ? 2 : 0;
                end
                ROUND_OVER: if(match_done) state<=GAME_OVER;
                default: begin end
            endcase
        end
    end
endmodule
