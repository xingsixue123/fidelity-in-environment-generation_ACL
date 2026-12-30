`timescale 1ns/1ps
module tb;
 reg [7:0] in_A,in_B;reg [1:0] in_operation;wire [7:0] out_c,expected;integer errors=0,samples=0,i;
 RefModule refd(in_A,in_B,in_operation,expected);TopModule dut(in_A,in_B,in_operation,out_c);
 initial begin
  for(in_operation=0;in_operation<3;in_operation=in_operation+1)for(i=0;i<100;i=i+1)begin in_A=$urandom;in_B=$urandom;#1;samples=samples+1;if(out_c!==expected)errors=errors+1;end
  in_operation=3;for(i=0;i<100;i=i+1)begin in_A=$urandom;in_B=$urandom;#1;samples=samples+1;if(out_c!==expected)errors=errors+1;end $finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
