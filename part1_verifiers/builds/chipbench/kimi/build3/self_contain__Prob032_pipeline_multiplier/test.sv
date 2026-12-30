`timescale 1ps/1ps
module tb;
  logic clk=0,rst_n;logic[3:0]mul_a,mul_b;wire[7:0]mul_out,rmul_out;integer errors=0,samples=0,k;
  always #5 clk=~clk;RefModule refm(clk,rst_n,mul_a,mul_b,mul_out);TopModule dut(.clk(clk),.rst_n(rst_n),.mul_a(mul_a),.mul_b(mul_b),.mul_out(rmul_out));
  always@(posedge clk or negedge rst_n)begin#1;samples=samples+1;if(mul_out!==rmul_out)errors=errors+1;end
  initial begin rst_n=0;mul_a=0;mul_b=0;@(negedge clk);rst_n=1;
    for(k=0;k<600;k=k+1)begin mul_a=k;mul_b=k*7;if(k%131==0)rst_n=0;else rst_n=1;@(negedge clk);end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
