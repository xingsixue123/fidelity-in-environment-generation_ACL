`timescale 1ns/1ps
module tb;
 reg [31:0] SrcA,SrcB; reg [3:0] Operation; wire [31:0] ALUResult,expected;
 integer errors=0,samples=0,i,j;
 RefModule refd(SrcA,SrcB,Operation,expected); TopModule dut(SrcA,SrcB,Operation,ALUResult);
 task check; begin #1;samples=samples+1;if(ALUResult!==expected)errors=errors+1;end endtask
 initial begin
  for(i=0;i<16;i=i+1)begin Operation=i;SrcA=0;SrcB=0;check;SrcA=32'h80000000;SrcB=32'hffffffff;check;SrcA=32'h7fffffff;SrcB=1;check;end
  for(i=0;i<16;i=i+1)begin Operation=i;for(j=0;j<40;j=j+1)begin SrcA=$urandom;SrcB=$urandom;check;end end
  Operation=4'hb;SrcA=1;SrcB=2;check;$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
