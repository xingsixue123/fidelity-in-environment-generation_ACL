`timescale 1ns/1ps
module tb;
 reg [1:0] ALUOp;reg [6:0] Funct7;reg [2:0] Funct3;wire [3:0] Operation,expected;
 integer errors=0,samples=0,a,f,g;
 RefModule refd(ALUOp,Funct7,Funct3,expected);TopModule dut(ALUOp,Funct7,Funct3,Operation);
 task check;begin #1;samples=samples+1;if(Operation!==expected)errors=errors+1;end endtask
 initial begin
  for(a=0;a<4;a=a+1)for(f=0;f<8;f=f+1)begin ALUOp=a;Funct3=f;Funct7=0;check;Funct7=7'b0100000;check;Funct7=7'h7f;check;end
  repeat(300)begin ALUOp=$urandom;Funct3=$urandom;Funct7=$urandom;check;end $finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
