`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk; reg A=0,B=0,Ci=0; wire D,Co,rD,rCo;
  integer errors=0,samples=0,i;
  RefModule refm(.A(A),.B(B),.Ci(Ci),.D(rD),.Co(rCo)); TopModule dut(.A(A),.B(B),.Ci(Ci),.D(D),.Co(Co));
  always @(negedge clk) begin samples=samples+1; if({D,Co}!=={rD,rCo}) errors=errors+1; end
  initial begin for(i=0;i<8;i=i+1) begin @(posedge clk); {A,B,Ci}<=i; end repeat(2) @(posedge clk); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #1000; $display("TIMEOUT"); $finish; end
endmodule
