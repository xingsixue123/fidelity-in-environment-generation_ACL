`timescale 1ns/1ps
module tb;
reg[1:0]ALUOp;reg[6:0]Funct7;reg[2:0]Funct3;wire[3:0]r,d;integer errors=0,samples=0,a,f3,f7;
RefModule refm(ALUOp,Funct7,Funct3,r);TopModule dut(ALUOp,Funct7,Funct3,d);
initial begin for(a=0;a<4;a=a+1)for(f3=0;f3<8;f3=f3+1)for(f7=0;f7<128;f7=f7+1)begin ALUOp=a;Funct3=f3;Funct7=f7;#1;samples=samples+1;if(r!==d)errors=errors+1;end $finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
