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

    logic clk = 0, rst = 0, d1 = 0, d2 = 0, sel = 0;
    logic out1_ref, out1_dut, out2_ref, out2_dut, out3_ref, out3_dut;
    always #5 clk = ~clk;
    RefModule ref_i(.*, .out1(out1_ref), .out2(out2_ref), .out3(out3_ref));
    TopModule dut_i(.*, .out1(out1_dut), .out2(out2_dut), .out3(out3_dut));
    initial begin
        repeat (3) @(posedge clk); #1 rst = 1;
        repeat (300) @(posedge clk) begin #1 d1 = $urandom_range(0,1); d2 = $urandom_range(0,1); sel = $urandom_range(0,1); note_sample((out1_dut === out1_ref) && (out2_dut === out2_ref) && (out3_dut === out3_ref)); end
        finish_check;
    end
endmodule
