`timescale 1ns/1ps
module tb;
reg [31:0] SrcA,SrcB; reg [3:0] Operation; wire [31:0] ALUResult,rresult;
integer errors=0,samples=0,i,j;
TopModule dut(SrcA,SrcB,Operation,ALUResult);
RefModule refm(SrcA,SrcB,Operation,rresult);
initial begin
  SrcA=0;SrcB=0;
  for(i=0;i<16;i=i+1) begin
    for(j=0;j<160;j=j+1) begin
      Operation=i; SrcA=$urandom; SrcB=$urandom;
      if(j==0) SrcB=0; if(j==1) SrcB=32; if(j==2) SrcB=SrcA;
      if(j==3) begin SrcA=32'h80000000;SrcB=1;end
      #1;samples=samples+1;if(ALUResult!==rresult)errors=errors+1;
    end
  end
  $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
