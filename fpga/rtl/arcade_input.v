// Eight independent input filters, instantiated explicitly like Lab 9 adders.
// Shared by BOTH Tetris and Street Fight: no game-specific input code here.
module arcade_input #(parameter DEBOUNCE_CYCLES = 500000)(
    input wire clk,
    input wire reset_n,
    input wire [7:0] controls_n,
    output wire [7:0] pressed
);
    debounce #(.COUNT_MAX(DEBOUNCE_CYCLES)) D0(clk, reset_n, controls_n[0], pressed[0]);
    debounce #(.COUNT_MAX(DEBOUNCE_CYCLES)) D1(clk, reset_n, controls_n[1], pressed[1]);
    debounce #(.COUNT_MAX(DEBOUNCE_CYCLES)) D2(clk, reset_n, controls_n[2], pressed[2]);
    debounce #(.COUNT_MAX(DEBOUNCE_CYCLES)) D3(clk, reset_n, controls_n[3], pressed[3]);
    debounce #(.COUNT_MAX(DEBOUNCE_CYCLES)) D4(clk, reset_n, controls_n[4], pressed[4]);
    debounce #(.COUNT_MAX(DEBOUNCE_CYCLES)) D5(clk, reset_n, controls_n[5], pressed[5]);
    debounce #(.COUNT_MAX(DEBOUNCE_CYCLES)) D6(clk, reset_n, controls_n[6], pressed[6]);
    debounce #(.COUNT_MAX(DEBOUNCE_CYCLES)) D7(clk, reset_n, controls_n[7], pressed[7]);
endmodule
