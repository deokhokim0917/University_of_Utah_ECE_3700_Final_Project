onerror {quit -code 1}
vlib work
vlog -work work ../rtl/*.v tb_match.v tb_link.v tb_io.v tb_system.v tb_tetris_stopwatch.v tb_display.v tb_p2_input.v
foreach test {tb_match tb_link tb_io tb_system tb_tetris_stopwatch tb_display tb_p2_input} {
    vsim -c work.$test
    run -all
    quit -sim
}
quit -code 0
