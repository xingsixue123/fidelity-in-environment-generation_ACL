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

    logic clk = 0, rst_n = 0; logic [7:0] a = 0, b = 0, c = 0;
    logic [7:0] d_ref, d_dut;
    always #5 clk = ~clk;
    RefModule ref_i(.*, .d(d_ref));
    TopModule dut_i(.*, .d(d_dut));

    initial begin
        int i;
        repeat (3) @(posedge clk); #1 rst_n = 1;
        for (i = 0; i < 100; i++) @(posedge clk) begin
            #1; a = $urandom_range(0,255); b = $urandom_range(0,255); c = $urandom_range(0,255);
            if (i == 0) begin a = 8'd10; b = 8'd3; c = 8'd20; end
            if (i == 1) begin a = 8'd255; b = 8'd128; c = 8'd127; end
            note_sample(d_dut === d_ref);
        end
        finish_check;
    end
endmodule
