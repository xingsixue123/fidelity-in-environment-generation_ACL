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

    logic clk = 0, rst = 1, signed_div_i = 0, start_i = 0, annul_i = 0;
    logic [31:0] opdata1_i = '0, opdata2_i = '0;
    logic [63:0] result_ref, result_dut;
    logic ready_ref, ready_dut;
    always #5 clk = ~clk;
    RefModule ref_i(.*, .result_o(result_ref), .ready_o(ready_ref));
    TopModule dut_i(.*, .result_o(result_dut), .ready_o(ready_dut));

    task automatic issue(input logic signed_mode, input logic [31:0] a, input logic [31:0] b);
        @(posedge clk); #1 signed_div_i = signed_mode; opdata1_i = a; opdata2_i = b; start_i = 1;
        repeat (40) begin @(posedge clk); #1 note_sample((ready_dut === ready_ref) && ((!ready_ref) || (result_dut === result_ref))); end
        @(posedge clk); #1 start_i = 0;
        repeat (3) begin @(posedge clk); #1 note_sample((ready_dut === ready_ref) && (!ready_dut || (result_dut === result_ref))); end
    endtask

    initial begin
        repeat (3) @(posedge clk); #1 rst = 0;
        issue(0, 32'd100, 32'd7); issue(0, 32'd7, 32'd100); issue(1, -32'd100, 32'd7);
        issue(1, 32'd100, -32'd7); issue(1, -32'd101, -32'd7); issue(0, 32'd123456789, 32'd1000);
        issue(0, 32'd123456789, 32'd0); issue(1, 32'h80000000, 32'd3);
        issue(0, 32'hffffffff, 32'd2); issue(1, 32'hffffffff, 32'd2);
        finish_check;
    end
endmodule
