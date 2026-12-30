`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg [7:0] A; wire [15:0] B,rB; integer errors=0,samples=0,i;
  RefModule refdut(.A(A),.B(rB)); TopModule dut(.*);
  task check;begin #1;samples=samples+1;if(B !== rB)errors=errors+1;end endtask
  initial begin for(i=0;i<256;i=i+1)begin A=i;check;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
