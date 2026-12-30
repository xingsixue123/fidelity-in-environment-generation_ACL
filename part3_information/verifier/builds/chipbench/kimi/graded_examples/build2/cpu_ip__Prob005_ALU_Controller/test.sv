`timescale 1ns/1ps
module tb;
reg [1:0] ALUOp;reg [6:0] Funct7;reg [2:0] Funct3;wire [3:0] Operation,rOperation;
integer errors=0,samples=0,i,j,k;
TopModule dut(ALUOp,Funct7,Funct3,Operation);RefModule refm(ALUOp,Funct7,Funct3,rOperation);
initial begin for(i=0;i<4;i=i+1)for(j=0;j<128;j=j+1)for(k=0;k<8;k=k+1)begin
 ALUOp=i;Funct7=j;Funct3=k;#1;samples=samples+1;if(Operation!==rOperation)errors=errors+1;
 end $finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
