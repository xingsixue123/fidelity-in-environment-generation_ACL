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


    logic [8:0] Cur_PC; logic [31:0] Imm, AluResult;
    logic JalrSel, Branch;
    logic [31:0] PC_Imm_ref, PC_Four_ref, BrPC_ref, PC_Imm_dut, PC_Four_dut, BrPC_dut;
    logic PcSel_ref, PcSel_dut;
    RefModule ref_i(.*, .PC_Imm(PC_Imm_ref), .PC_Four(PC_Four_ref), .BrPC(BrPC_ref), .PcSel(PcSel_ref));
    TopModule dut_i(.*, .PC_Imm(PC_Imm_dut), .PC_Four(PC_Four_dut), .BrPC(BrPC_dut), .PcSel(PcSel_dut));

    initial begin
        for (int i = 0; i < 400; i++) begin
            Cur_PC = $urandom_range(0, 511);
            Imm = $urandom;
            {JalrSel, Branch} = $urandom_range(0,3);
            AluResult = $urandom;
            if (i < 4) AluResult = (i & 1);
            #1 note_sample((PC_Imm_dut === PC_Imm_ref) && (PC_Four_dut === PC_Four_ref) && (BrPC_dut === BrPC_ref) && (PcSel_dut === PcSel_ref));
        end
        finish_check;
    end
endmodule
