`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg [31:0] SrcA;
reg [31:0] SrcB;
reg [3:0] Operation;
wire [31:0] ALUResult_ref, ALUResult_dut;
RefModule good(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_ref));
TopModule dut(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_dut));
task check; begin samples=samples+1;
for(j=0;j<32;j=j+1) if(ALUResult_ref[j]!==1'bx && ALUResult_ref[j]!==ALUResult_dut[j]) errors=errors+1;
end endtask
initial begin
SrcA=0;
SrcB=0;
Operation=0;
for(i=0;i<1000;i=i+1) begin #5;
SrcA=$urandom;
SrcB=$urandom;
Operation=(i%16==11?12:i%16);
#1;check;
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
