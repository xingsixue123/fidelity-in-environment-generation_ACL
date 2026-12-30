`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg [31:0] SrcA=0,SrcB=0; reg [3:0] Operation=0;
  wire [31:0] ALUResult,rALUResult;
  integer errors=0,samples=0,i,j;
  RefModule refm(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(rALUResult));
  TopModule dut(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult));
  always @(negedge clk) begin samples=samples+1; if(ALUResult!==rALUResult) errors=errors+1; end
  initial begin
    for(i=0;i<16;i=i+1) begin
      for(j=0;j<40;j=j+1) begin
        @(posedge clk); Operation<=i; SrcA<=$urandom; SrcB<=$urandom;
      end
      @(posedge clk); Operation<=i; SrcA<=32'h80000000; SrcB<=32'hffffffff;
      @(posedge clk); SrcA<=32'h7fffffff; SrcB<=32'h0000001f;
      @(posedge clk); SrcA<=0; SrcB<=0;
    end
    repeat(2) @(posedge clk); $finish;
  end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #100000; $display("TIMEOUT"); $finish; end
endmodule
