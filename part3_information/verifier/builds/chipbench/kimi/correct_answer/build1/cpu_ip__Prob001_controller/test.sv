`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg [6:0] Opcode;
    wire ALUSrc;
    wire MemtoReg;
    wire RegWrite;
    wire MemRead;
    wire MemWrite;
    wire [1:0] ALUOp;
    wire Branch;
    wire JalrSel;
    wire [1:0] RWSel;
    wire ALUSrc_ref;
    wire ALUSrc_dut;
    wire MemtoReg_ref;
    wire MemtoReg_dut;
    wire RegWrite_ref;
    wire RegWrite_dut;
    wire MemRead_ref;
    wire MemRead_dut;
    wire MemWrite_ref;
    wire MemWrite_dut;
    wire [1:0] ALUOp_ref;
    wire [1:0] ALUOp_dut;
    wire Branch_ref;
    wire Branch_dut;
    wire JalrSel_ref;
    wire JalrSel_dut;
    wire [1:0] RWSel_ref;
    wire [1:0] RWSel_dut;

    RefModule ref_i (
        .Opcode(Opcode),
        .ALUSrc(ALUSrc_ref),
        .MemtoReg(MemtoReg_ref),
        .RegWrite(RegWrite_ref),
        .MemRead(MemRead_ref),
        .MemWrite(MemWrite_ref),
        .ALUOp(ALUOp_ref),
        .Branch(Branch_ref),
        .JalrSel(JalrSel_ref),
        .RWSel(RWSel_ref));
    TopModule dut_i (
        .Opcode(Opcode),
        .ALUSrc(ALUSrc_dut),
        .MemtoReg(MemtoReg_dut),
        .RegWrite(RegWrite_dut),
        .MemRead(MemRead_dut),
        .MemWrite(MemWrite_dut),
        .ALUOp(ALUOp_dut),
        .Branch(Branch_dut),
        .JalrSel(JalrSel_dut),
        .RWSel(RWSel_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({ALUSrc_ref, MemtoReg_ref, RegWrite_ref, MemRead_ref, MemWrite_ref, ALUOp_ref, Branch_ref, JalrSel_ref, RWSel_ref} !== {ALUSrc_dut, MemtoReg_dut, RegWrite_dut, MemRead_dut, MemWrite_dut, ALUOp_dut, Branch_dut, JalrSel_dut, RWSel_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
Opcode=0; check;
for (i=0;i<128;i=i+1) begin Opcode=i; check; end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
