`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg [8:0] Cur_PC;
    reg [31:0] Imm;
    reg JalrSel;
    reg Branch;
    reg [31:0] AluResult;
    wire [31:0] PC_Imm;
    wire [31:0] PC_Four;
    wire [31:0] BrPC;
    wire PcSel;
    wire [31:0] PC_Imm_ref;
    wire [31:0] PC_Imm_dut;
    wire [31:0] PC_Four_ref;
    wire [31:0] PC_Four_dut;
    wire [31:0] BrPC_ref;
    wire [31:0] BrPC_dut;
    wire PcSel_ref;
    wire PcSel_dut;

    RefModule ref_i (
        .Cur_PC(Cur_PC),
        .Imm(Imm),
        .JalrSel(JalrSel),
        .Branch(Branch),
        .AluResult(AluResult),
        .PC_Imm(PC_Imm_ref),
        .PC_Four(PC_Four_ref),
        .BrPC(BrPC_ref),
        .PcSel(PcSel_ref));
    TopModule dut_i (
        .Cur_PC(Cur_PC),
        .Imm(Imm),
        .JalrSel(JalrSel),
        .Branch(Branch),
        .AluResult(AluResult),
        .PC_Imm(PC_Imm_dut),
        .PC_Four(PC_Four_dut),
        .BrPC(BrPC_dut),
        .PcSel(PcSel_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({PC_Imm_ref, PC_Four_ref, BrPC_ref, PcSel_ref} !== {PC_Imm_dut, PC_Four_dut, BrPC_dut, PcSel_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
Cur_PC=0;Imm=0;JalrSel=0;Branch=0;AluResult=0;check;
repeat(1000)begin Cur_PC=$urandom;Imm=$urandom;JalrSel=$urandom;Branch=$urandom;AluResult=$urandom;check;end
Cur_PC=9'h1ff;Imm=-1;JalrSel=0;Branch=1;AluResult=1;check;JalrSel=1;check;
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
