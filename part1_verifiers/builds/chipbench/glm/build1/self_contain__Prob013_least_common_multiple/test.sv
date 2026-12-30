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

    logic clk = 0, rst_n = 0, vld_in = 0;
    logic [7:0] A = 0, B = 0;
    logic [15:0] lcm_ref, lcm_dut; logic [7:0] mcd_ref, mcd_dut; logic vld_ref, vld_dut;
    always #5 clk = ~clk;
    RefModule ref_i(.*, .lcm_out(lcm_ref), .mcd_out(mcd_ref), .vld_out(vld_ref));
    TopModule dut_i(.*, .lcm_out(lcm_dut), .mcd_out(mcd_dut), .vld_out(vld_dut));

    task automatic issue(input logic [7:0] a, input logic [7:0] b);
        @(posedge clk); #1 A = a; B = b; vld_in = 1;
        repeat (40) begin @(posedge clk); #1 note_sample((vld_dut === vld_ref) && ((!vld_dut) || ((lcm_dut === lcm_ref) && (mcd_dut === mcd_ref)))); end
        @(posedge clk); #1 vld_in = 0;
    endtask

    initial begin
        repeat (3) @(posedge clk); #1 rst_n = 1;
        issue(12, 18); issue(1, 17); issue(255, 15); issue(40, 60); issue(0, 5); issue(5, 0); issue(100, 75); issue(128, 96);
        finish_check;
    end
endmodule
