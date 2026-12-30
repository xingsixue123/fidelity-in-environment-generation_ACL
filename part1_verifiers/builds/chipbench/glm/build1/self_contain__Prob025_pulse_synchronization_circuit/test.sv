`timescale 1ns/1ns

module tb;
    timeunit 1ns;
    timeprecision 1ns;
    integer stats_errors = 0;
    integer stats_samples = 0;
    integer stats_errors_clk = 0;
    integer stats_first_time = 0;

    bit clk_rise = 0;
    bit clk_fall = 0;
    bit strobe = 0;
    int timeout_cycles = 100000;

    initial begin
        $dumpfile("wave.vcd");
        $dumpvars(0, tb);
    end

    task automatic wait_for_end_of_timestep;
        repeat (6) begin
            strobe <= !strobe;
            @(strobe);
        end
    endtask

    task automatic note_sample;
        input logic ok;
        begin
            stats_samples = stats_samples + 1;
            if (!ok) begin
                if (stats_errors == 0) stats_first_time = $time;
                stats_errors = stats_errors + 1;
            end
        end
    endtask

    task automatic note_clk_sample;
        input logic ok;
        begin
            stats_samples = stats_samples + 1;
            if (!ok) begin
                if (stats_errors == 0) stats_first_time = $time;
                stats_errors = stats_errors + 1;
            end
        end
    endtask

    task automatic finish_check;
        begin
            $display("Simulation finished at %0t", $time);
            $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
            $finish;
        end
    endtask

    initial begin
        #(timeout_cycles * 10);
        $display("TIMEOUT");
        $finish;
    end

    logic clk_fast = 0, clk_slow = 0, rst_n = 0, data_in = 0;
    logic data_ref, data_dut;
    always #1 clk_fast = ~clk_fast;
    always #10 clk_slow = ~clk_slow;
    RefModule ref_i(.*, .data_out(data_ref));
    TopModule dut_i(.*, .data_out(data_dut));
    initial begin
        repeat (20) @(posedge clk_slow); #1 rst_n = 1;
        repeat (600) @(posedge clk_slow) begin
            repeat (10) @(posedge clk_fast) begin #0 data_in = ($urandom_range(0,19) == 0); note_sample(data_dut === data_ref); end
        end
        finish_check;
    end
endmodule
