`timescale 1ns/1ps
module tb;
logic [31:0] SrcA;
logic [31:0] SrcB;
logic [3:0] Operation;
logic [31:0] ALUResult_ref;
logic [31:0] ALUResult_dut;
logic tick=0; always #5 tick=~tick;
RefModule good(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_ref));
TopModule dut(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; for(int k=0;k<32;k=k+1) if(ALUResult_ref[k] !== 1'bx && ALUResult_ref[k] !== ALUResult_dut[k]) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge tick or negedge tick) begin #1; sample(); end
initial begin

SrcA=0; SrcB=0; Operation=0;
for(integer i=0;i<350;i=i+1) begin
  @(negedge tick);
  SrcA=$urandom;
SrcB=$urandom;
Operation=$urandom;
  
  if(Operation==11) Operation=10;
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
