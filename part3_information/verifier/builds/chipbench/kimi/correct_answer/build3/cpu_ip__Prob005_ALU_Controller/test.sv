`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg [1:0] ALUOp; reg [6:0] Funct7; reg [2:0] Funct3; wire [3:0] Operation,rOperation;
  integer errors=0,samples=0,i,j,k;
  RefModule refdut(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(rOperation)); TopModule dut(.*);
  task check; begin #1; samples=samples+1; if(Operation !== rOperation) errors=errors+1; end endtask
  initial begin for(i=0;i<4;i=i+1) for(j=0;j<8;j=j+1) for(k=0;k<128;k=k+1) begin ALUOp=i;Funct3=j;Funct7=k;check;end $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000; $display("TIMEOUT"); $finish; end
endmodule
