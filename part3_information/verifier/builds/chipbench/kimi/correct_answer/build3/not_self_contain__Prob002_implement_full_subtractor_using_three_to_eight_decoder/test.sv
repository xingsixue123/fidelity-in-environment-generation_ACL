`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg A,B,Ci; wire D,Co,rD,rCo; integer errors=0,samples=0,i;
  RefModule refdut(.A(A),.B(B),.Ci(Ci),.D(rD),.Co(rCo)); TopModule dut(.*);
  task check; begin #1;samples=samples+1;if({D,Co} !== {rD,rCo})errors=errors+1;end endtask
  initial begin for(i=0;i<8;i=i+1)begin{A,B,Ci}=i;check;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
