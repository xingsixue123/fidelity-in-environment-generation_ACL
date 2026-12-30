`timescale 1ns/1ps
module tb;
  reg clk=0;always #5 clk=~clk;reg rst_n;reg[3:0]mul_a,mul_b;wire[7:0]mul_out,rmul_out;integer errors=0,samples=0,i,j;
  RefModule refdut(.clk(clk),.rst_n(rst_n),.mul_a(mul_a),.mul_b(mul_b),.mul_out(rmul_out));TopModule dut(.*);
  task tick;begin @(posedge clk);#1;samples=samples+1;if(mul_out!==rmul_out)errors=errors+1;end endtask
  initial begin rst_n=0;mul_a=0;mul_b=0;#1;samples=samples+1;if(mul_out!==rmul_out)errors=errors+1;tick;rst_n=1;
    for(i=0;i<16;i=i+1)for(j=0;j<16;j=j+1)begin mul_a=i;mul_b=j;tick;end
    for(i=0;i<200;i=i+1)begin mul_a=$urandom;mul_b=$urandom;if(i%79==0)rst_n=0;else if(i%79==2)rst_n=1;tick;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
