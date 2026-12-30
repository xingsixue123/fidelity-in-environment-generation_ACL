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

    logic clk = 0, rst = 1, flush = 0, branch_flag_i = 0;
    logic [5:0] stall = '0;
    logic [31:0] new_pc = '0, branch_target_address_i = '0;
    logic [31:0] pc_ref, pc_dut;
    logic ce_ref, ce_dut;
    always #5 clk = ~clk;
    RefModule ref_i(.*, .pc(pc_ref), .ce(ce_ref));
    TopModule dut_i(.*, .pc(pc_dut), .ce(ce_dut));

    initial begin
        repeat (3) @(posedge clk);
        #1 rst = 0;
        repeat (400) @(posedge clk) begin
            if ($urandom_range(0,7) == 0) rst = 1; else rst = 0;
            flush = $urandom_range(0,3) == 0;
            stall = $urandom_range(0,63);
            new_pc = $urandom;
            branch_flag_i = $urandom_range(0,1);
            branch_target_address_i = $urandom;
            if (rst || flush) branch_flag_i = 0;
            #1 note_sample((pc_dut === pc_ref) && (ce_dut === ce_ref));
        end
        finish_check;
    end
endmodule
