`timescale 1ns/1ns
module tb;

    logic [8:0] Cur_PC;
    logic [31:0] Imm;
    logic JalrSel;
    logic Branch;
    logic [31:0] AluResult;
    wire [31:0] PC_Imm_ref;
    wire [31:0] PC_Imm_dut;
    wire [31:0] PC_Four_ref;
    wire [31:0] PC_Four_dut;
    wire [31:0] BrPC_ref;
    wire [31:0] BrPC_dut;
    wire PcSel_ref;
    wire PcSel_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (PC_Imm_ref !== PC_Imm_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (PC_Four_ref !== PC_Four_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (BrPC_ref !== BrPC_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (PcSel_ref !== PcSel_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask



    RefModule ref_i (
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

    TopModule dut_i (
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
repeat (4000) begin
        Cur_PC = $urandom & 511; Imm = $urandom; JalrSel = $urandom & 1;
        Branch = $urandom & 1; AluResult = $urandom;
        #1 check();
    end
        $display("Mismatches: %0d in %0d samples", errors, samples);
        if (errors) $display("First mismatch at %0t", first_err);
        $finish;
    end

    initial begin
        #100000;
        $display("TIMEOUT");
        $display("Mismatches: %0d in %0d samples", errors, samples);
        $finish;
    end
endmodule
