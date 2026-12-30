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

    localparam WIDTH = 8;
    logic wclk = 0, rclk = 0, wrstn = 0, rrstn = 0, winc = 0, rinc = 0;
    logic [WIDTH-1:0] wdata = 0, rdata_ref, rdata_dut;
    logic wfull_ref, wfull_dut, rempty_ref, rempty_dut;
    always #4 wclk = ~wclk;
    always #6 rclk = ~rclk;
    RefModule ref_i(.*, .rdata(rdata_ref), .wfull(wfull_ref), .rempty(rempty_ref));
    TopModule dut_i(.*, .rdata(rdata_dut), .wfull(wfull_dut), .rempty(rempty_dut));

    initial begin
        repeat (8) @(posedge wclk); #1 wrstn = 1; rrstn = 1;
        repeat (700) @(posedge wclk) begin
            #1; winc = $urandom_range(0,1); wdata = $urandom_range(0,255);
        end
        repeat (500) @(posedge rclk) begin
            #1; rinc = $urandom_range(0,1);
            note_sample((rdata_dut === rdata_ref) && (wfull_dut === wfull_ref) && (rempty_dut === rempty_ref));
        end
        repeat (100) @(posedge wclk) begin
            note_sample((rdata_dut === rdata_ref) && (wfull_dut === wfull_ref) && (rempty_dut === rempty_ref));
        end
        finish_check;
    end
endmodule
