`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg [3:0] A_in,B_in; reg C_1; wire [3:0] S,rS; wire CO,rCO; integer errors=0,samples=0,i;
  RefModule refdut(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(rS),.CO(rCO)); TopModule dut(.*);
  task check;begin #1;samples=samples+1;if({S,CO} !== {rS,rCO})errors=errors+1;end endtask
  initial begin for(i=0;i<512;i=i+1)begin{A_in,B_in,C_1}=i;check;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
