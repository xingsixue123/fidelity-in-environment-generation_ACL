`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg [31:0] SrcA,SrcB; reg [3:0] Operation;
  wire [31:0] ALUResult,rALUResult;
  integer errors=0,samples=0,i,j;
  RefModule refdut(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(rALUResult));
  TopModule dut(.*);
  task check; begin #1; samples=samples+1; if(ALUResult !== rALUResult) errors=errors+1; end endtask
  initial begin
    for(i=0;i<16;i=i+1) begin
      Operation=i; SrcA=32'h80000001; SrcB=32'hffffffff; check;
      SrcA=32'h7fffffff; SrcB=32'h00000020; check;
      SrcA=32'h12345678; SrcB=32'h0000001f; check;
      SrcA=0; SrcB=0; check;
      for(j=0;j<32;j=j+1) begin SrcA=$urandom; SrcB=$urandom; check; end
    end
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000; $display("TIMEOUT"); $finish; end
endmodule
