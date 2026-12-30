`timescale 1ns/1ps
module tb;
logic [1:0] ALUOp;
logic [6:0] Funct7;
logic [2:0] Funct3;
logic [3:0] Operation_ref;
logic [3:0] Operation_dut;
logic tick=0; always #5 tick=~tick;
RefModule good(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(Operation_ref));
TopModule dut(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(Operation_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; for(int k=0;k<4;k=k+1) if(Operation_ref[k] !== 1'bx && Operation_ref[k] !== Operation_dut[k]) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge tick or negedge tick) begin #1; sample(); end
initial begin

ALUOp=0; Funct7=0; Funct3=0;
for(integer i=0;i<350;i=i+1) begin
  @(negedge tick);
  ALUOp=$urandom;
Funct7=$urandom;
Funct3=$urandom;
  
  
if(i<96) begin ALUOp=(i/24)%4;Funct3=(i/3)%8;Funct7=(i%3==0)?0:(i%3==1?32:1);end
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
