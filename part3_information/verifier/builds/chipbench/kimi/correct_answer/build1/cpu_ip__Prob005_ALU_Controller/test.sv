`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg [1:0] ALUOp;
    reg [6:0] Funct7;
    reg [2:0] Funct3;
    wire [3:0] Operation;
    wire [3:0] Operation_ref;
    wire [3:0] Operation_dut;

    RefModule ref_i (
        .ALUOp(ALUOp),
        .Funct7(Funct7),
        .Funct3(Funct3),
        .Operation(Operation_ref));
    TopModule dut_i (
        .ALUOp(ALUOp),
        .Funct7(Funct7),
        .Funct3(Funct3),
        .Operation(Operation_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({Operation_ref} !== {Operation_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
ALUOp=0;Funct7=0;Funct3=0;check;
for(i=0;i<4096;i=i+1)begin {ALUOp,Funct7,Funct3}=i;check;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
