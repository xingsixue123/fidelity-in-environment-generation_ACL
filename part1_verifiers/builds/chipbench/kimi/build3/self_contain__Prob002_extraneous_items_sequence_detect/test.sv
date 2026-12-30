`timescale 1ps/1ps
module tb;
  logic clk=0,rst_n,a;wire match,rmatch;integer errors=0,samples=0,k,j;logic[8:0]pattern;
  always #5 clk=~clk;RefModule refm(clk,rst_n,a,match);TopModule dut(.clk(clk),.rst_n(rst_n),.a(a),.match(rmatch));
  always@(posedge clk)begin#1;samples=samples+1;if(match!==rmatch)errors=errors+1;end
  initial begin rst_n=0;a=0;@(negedge clk);rst_n=1;
    for(j=0;j<8;j=j+1)begin pattern={3'b011,j[2:0],3'b110};for(k=8;k>=0;k=k-1)begin a=pattern[k];@(negedge clk);end end
    for(k=0;k<1000;k=k+1)begin a=$urandom;if(k%173==0)rst_n=0;else rst_n=1;@(negedge clk);end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
