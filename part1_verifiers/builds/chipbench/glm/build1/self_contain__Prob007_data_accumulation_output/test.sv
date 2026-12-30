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

    logic clk = 0, rst_n = 0, valid_a = 0, ready_b = 1;
    logic [7:0] data_in = 0;
    logic ready_ref, ready_dut, valid_ref, valid_dut;
    logic [9:0] data_ref, data_dut;
    always #5 clk = ~clk;
    RefModule ref_i(.*, .ready_a(ready_ref), .valid_b(valid_ref), .data_out(data_ref));
    TopModule dut_i(.*, .ready_a(ready_dut), .valid_b(valid_dut), .data_out(data_dut));
    initial begin
        repeat (3) @(posedge clk); #1 rst_n = 1;
        repeat (300) @(posedge clk) begin #1 valid_a = $urandom_range(0,1); ready_b = $urandom_range(0,3) != 0; data_in = $urandom_range(0,255); note_sample((ready_dut === ready_ref) && (valid_dut === valid_ref) && ((!valid_dut) || (data_dut === data_ref))); end
        finish_check;
    end
endmodule
