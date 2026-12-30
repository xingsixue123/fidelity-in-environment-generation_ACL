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

    logic clk = 0, rst_n = 0, read_en = 0, write_en = 0;
    logic [7:0] read_addr = 0, write_addr = 0;
    logic [3:0] write_data = 0, read_ref, read_dut;
    always #5 clk = ~clk;
    RefModule ref_i(.*, .read_data(read_ref));
    TopModule dut_i(.*, .read_data(read_dut));
    initial begin
        repeat (3) @(posedge clk); #1 rst_n = 1;
        repeat (300) @(posedge clk) begin
            #1; read_en = $urandom_range(0,1); write_en = $urandom_range(0,1);
            read_addr = $urandom_range(0,9); write_addr = $urandom_range(0,9); write_data = $urandom_range(0,15);
            note_sample(read_dut === read_ref);
        end
        finish_check;
    end
endmodule
