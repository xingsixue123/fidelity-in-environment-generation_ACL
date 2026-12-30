`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk; reg [3:0] A_in=0,B_in=0; reg C_1=0; wire [3:0] S,rS; wire CO,rCO;
  integer errors=0,samples=0,i;
  RefModule refm(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(rS),.CO(rCO)); TopModule dut(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S),.CO(CO));
  always @(negedge clk) begin samples=samples+1; if({S,CO}!=={rS,rCO}) errors=errors+1; end
  initial begin for(i=0;i<512;i=i+1) begin @(posedge clk); {A_in,B_in,C_1}<=i; end repeat(2) @(posedge clk); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #10000; $display("TIMEOUT"); $finish; end
endmodule
