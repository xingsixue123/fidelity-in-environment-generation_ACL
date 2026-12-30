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

    logic rst = 1; logic [31:0] excepttype_i = 0, cp0_epc_i = 0;
    logic stallreq_from_if = 0, stallreq_from_id = 0, stallreq_from_ex = 0, stallreq_from_mem = 0;
    logic [31:0] new_pc_ref, new_pc_dut; logic flush_ref, flush_dut; logic [5:0] stall_ref, stall_dut;
    RefModule ref_i(.*, .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref));
    TopModule dut_i(.*, .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut));

    initial begin
        #1;
        for (int i = 0; i < 300; i++) begin
            rst = (i < 3) || ($urandom_range(0,9) == 0);
            if ($urandom_range(0,2) == 0) begin
                case ($urandom_range(0,5))
                    0: excepttype_i = 32'h00000001;
                    1: excepttype_i = 32'h00000008;
                    2: excepttype_i = 32'h0000000a;
                    3: excepttype_i = 32'h0000000c;
                    4: excepttype_i = 32'h0000000d;
                    5: excepttype_i = 32'h0000000e;
                endcase
            end else excepttype_i = 0;
            cp0_epc_i = $urandom;
            {stallreq_from_mem, stallreq_from_ex, stallreq_from_id, stallreq_from_if} = $urandom_range(0,15);
            #1 note_sample((stall_dut === stall_ref) && (flush_dut === flush_ref) && (new_pc_dut === new_pc_ref));
        end
        finish_check;
    end
endmodule
