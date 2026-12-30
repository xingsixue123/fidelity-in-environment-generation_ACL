`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg [1:0] ALUOp;
reg [6:0] Funct7;
reg [2:0] Funct3;
wire [3:0] Operation_ref, Operation_dut;
RefModule good(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(Operation_ref));
TopModule dut(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(Operation_dut));
task check; begin samples=samples+1;
for(j=0;j<4;j=j+1) if(Operation_ref[j]!==1'bx && Operation_ref[j]!==Operation_dut[j]) errors=errors+1;
end endtask
initial begin
ALUOp=0;
Funct7=0;
Funct3=0;
for(i=0;i<500;i=i+1) begin #5;
ALUOp=i<96?i/24:$urandom;
Funct7=i<96?(i%3==0?0:i%3==1?32:127):$urandom;
Funct3=i<96?(i/3)%8:$urandom;
#1;check;
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
