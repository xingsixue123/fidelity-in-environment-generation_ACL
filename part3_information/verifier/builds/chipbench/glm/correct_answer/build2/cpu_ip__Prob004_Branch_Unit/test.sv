`timescale 1ns/1ns
module tb;
    localparam integer MAX_SAMPLES = 100000;

    integer errors;
    integer samples;
    integer iteration;

    logic [9-1:0] Cur_PC;
    logic [32-1:0] Imm;
    logic JalrSel;
    logic Branch;
    logic [32-1:0] AluResult;
    logic [32-1:0] PC_Imm_ref, PC_Imm_dut;
    logic [32-1:0] PC_Four_ref, PC_Four_dut;
    logic [32-1:0] BrPC_ref, BrPC_dut;
    logic PcSel_ref, PcSel_dut;


    task drive_inputs;
        begin
            Cur_PC = $urandom;
            Imm = $urandom;
            JalrSel = $urandom & 1'b1;
            Branch = $urandom & 1'b1;
            AluResult = $urandom;
        end
    endtask

    task take_sample;
        begin
            if (samples < MAX_SAMPLES) begin
                samples = samples + 1;
                if (({PC_Imm_ref, PC_Four_ref, BrPC_ref, PcSel_ref}) !== ({PC_Imm_dut, PC_Four_dut, BrPC_dut, PcSel_dut})) begin
                    errors = errors + 1;
                end
            end
        end
    endtask





    RefModule reference (
        .Cur_PC(Cur_PC),
        .Imm(Imm),
        .JalrSel(JalrSel),
        .Branch(Branch),
        .AluResult(AluResult),
        .PC_Imm(PC_Imm_ref),
        .PC_Four(PC_Four_ref),
        .BrPC(BrPC_ref),
        .PcSel(PcSel_ref)
    );

    TopModule candidate (
        .Cur_PC(Cur_PC),
        .Imm(Imm),
        .JalrSel(JalrSel),
        .Branch(Branch),
        .AluResult(AluResult),
        .PC_Imm(PC_Imm_dut),
        .PC_Four(PC_Four_dut),
        .BrPC(BrPC_dut),
        .PcSel(PcSel_dut)
    );

    initial begin
        errors = 0;
        samples = 0;
    iteration = 0;
        Cur_PC = '0;
        Imm = '0;
        JalrSel = 1'b0;
        Branch = 1'b0;
        AluResult = '0;

        repeat (5000) begin

            drive_inputs;
            #1;
            take_sample;
            drive_inputs;
            #1;
            take_sample;
        end
        #10;
        $display("Mismatches: %0d in %0d samples", errors, samples);
        $finish;
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule

