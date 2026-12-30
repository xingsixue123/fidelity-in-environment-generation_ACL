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

    logic clk = 0, rst = 1, we_i = 0, is_in_delayslot_i = 0;
    logic [4:0] waddr_i = 0, raddr_i = 0;
    logic [31:0] data_i = 0, excepttype_i = 0, current_inst_addr_i = 0;
    logic [5:0] int_i = 0;
    logic [31:0] data_ref, data_dut, count_ref, count_dut, compare_ref, compare_dut;
    logic [31:0] status_ref, status_dut, cause_ref, cause_dut, epc_ref, epc_dut;
    logic [31:0] config_ref, config_dut, prid_ref, prid_dut;
    logic timer_ref, timer_dut;
    always #5 clk = ~clk;
    RefModule ref_i(.*, .data_o(data_ref), .count_o(count_ref), .compare_o(compare_ref), .status_o(status_ref), .cause_o(cause_ref), .epc_o(epc_ref), .config_o(config_ref), .prid_o(prid_ref), .timer_int_o(timer_ref));
    TopModule dut_i(.*, .data_o(data_dut), .count_o(count_dut), .compare_o(compare_dut), .status_o(status_dut), .cause_o(cause_dut), .epc_o(epc_dut), .config_o(config_dut), .prid_o(prid_dut), .timer_int_o(timer_dut));

    initial begin
        repeat (3) @(posedge clk); #1 rst = 0;
        repeat (500) @(posedge clk) begin
            #1;
            we_i = $urandom_range(0,1);
            waddr_i = 9 + $urandom_range(0,6);
            data_i = $urandom;
            raddr_i = 9 + $urandom_range(0,7);
            int_i = $urandom_range(0,63);
            current_inst_addr_i = $urandom;
            is_in_delayslot_i = $urandom_range(0,1);
            if ($urandom_range(0,3) == 0) excepttype_i = 32'h1 << $urandom_range(0,4);
            else excepttype_i = 0;
            note_sample((data_dut === data_ref) && (count_dut === count_ref) && (compare_dut === compare_ref) && (status_dut === status_ref) && (cause_dut === cause_ref) && (epc_dut === epc_ref) && (config_dut === config_ref) && (prid_dut === prid_ref) && (timer_dut === timer_ref));
        end
        finish_check;
    end
endmodule
