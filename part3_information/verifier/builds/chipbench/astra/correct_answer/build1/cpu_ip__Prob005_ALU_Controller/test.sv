`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg [1:0] ALUOp=0;
reg [6:0] Funct7=0;
reg [2:0] Funct3=0;
wire [3:0] Operation_ref,Operation_dut;
RefModule oracle(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(Operation_ref));
TopModule dut(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(Operation_dut));

task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if({Operation_dut} !== {Operation_ref}) bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{Operation_ref},{Operation_dut});end
 end end endtask
initial begin
#1;ALUOp='1;Funct7='1;Funct3='1;#1;ALUOp=0;Funct7=0;Funct3=0;#1;checking=1;
for(i=0;i<4096;i=i+1) begin {ALUOp,Funct7,Funct3}=i^(i>>1);#2;check;end
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
