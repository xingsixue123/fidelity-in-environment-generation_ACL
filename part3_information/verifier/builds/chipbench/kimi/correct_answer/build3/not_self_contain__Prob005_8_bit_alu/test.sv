`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg [7:0] in_A,in_B; reg [1:0] in_operation; wire [7:0] out_c,rout_c;
  integer errors=0,samples=0,i,j;
  RefModule refdut(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(rout_c)); TopModule dut(.*);
  task check;begin #1;samples=samples+1;if(out_c !== rout_c)errors=errors+1;end endtask
  initial begin for(i=0;i<4;i=i+1)begin in_operation=i;in_A=0;in_B=0;check;in_A=8'hff;in_B=1;check;in_A=8'h80;in_B=8'h7f;check;for(j=0;j<200;j=j+1)begin in_A=$urandom;in_B=$urandom;check;end end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
