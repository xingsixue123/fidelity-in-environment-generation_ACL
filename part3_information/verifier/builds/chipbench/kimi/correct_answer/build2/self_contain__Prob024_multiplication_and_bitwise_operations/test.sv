`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk; reg [7:0] A=0; wire [15:0] B,rB; integer errors=0,samples=0,i;
  RefModule refm(.A(A),.B(rB)); TopModule dut(.A(A),.B(B));
  always @(negedge clk) begin samples=samples+1; if(B!==rB) errors=errors+1; end
  initial begin for(i=0;i<256;i=i+1) begin @(posedge clk); A<=i; end repeat(2) @(posedge clk); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #5000; $display("TIMEOUT"); $finish; end
endmodule
