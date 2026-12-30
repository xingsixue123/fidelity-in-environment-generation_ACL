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


    logic [31:0] SrcA, SrcB, ALUResult_ref, ALUResult_dut;
    logic [3:0] Operation;
    RefModule ref_i(.*, .ALUResult(ALUResult_ref));
    TopModule dut_i(.*, .ALUResult(ALUResult_dut));

    initial begin
        for (int op = 0; op < 16; op++) begin
            Operation = op[3:0];
            for (int i = 0; i < 48; i++) begin
                SrcA = $urandom;
                SrcB = $urandom;
                if (i == 0) begin SrcA = 0; SrcB = 0; end
                if (i == 1) begin SrcA = '1; SrcB = '1; end
                if (i == 2) begin SrcA = 32'h80000000; SrcB = 1; end
                if (i == 3) begin SrcA = 32'h7fffffff; SrcB = 32'hffffffff; end
                if (i == 4) begin SrcA = $urandom; SrcB = 32 << $urandom_range(0,4); end
                #1 note_sample(ALUResult_dut === ALUResult_ref);
            end
        end
        finish_check;
    end
endmodule
