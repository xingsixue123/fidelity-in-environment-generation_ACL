`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg [31:0] SrcA;
    reg [31:0] SrcB;
    reg [3:0] Operation;
    wire [31:0] ALUResult;
    wire [31:0] ALUResult_ref;
    wire [31:0] ALUResult_dut;

    RefModule ref_i (
        .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation),
        .ALUResult(ALUResult_ref));
    TopModule dut_i (
        .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation),
        .ALUResult(ALUResult_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({ALUResult_ref} !== {ALUResult_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
SrcA=0;SrcB=0;Operation=0;check;
for(i=0;i<16;i=i+1)begin Operation=i;SrcA=32'h80000001;SrcB=32'hffffffff;check;SrcA=32'h7fffffff;SrcB=31;check;end
repeat(1000)begin SrcA=$urandom;SrcB=$urandom;Operation=$urandom;check;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
