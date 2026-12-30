`timescale 1ps/1ps
module tb;
  logic clk=0,rst_n,a;wire match,rmatch;integer errors=0,samples=0,k;logic[7:0]stream;
  always #5 clk=~clk;RefModule refm(clk,rst_n,a,match);TopModule dut(.clk(clk),.rst_n(rst_n),.a(a),.match(rmatch));
  always@(posedge clk)begin#1;samples=samples+1;if(match!==rmatch)errors=errors+1;end
  initial begin rst_n=1;a=0;#1 rst_n=0;@(negedge clk);rst_n=1;
    stream=8'b01110001;for(k=7;k>=0;k=k-1)begin a=stream[k];@(negedge clk);end
    for(k=0;k<500;k=k+1)begin a=$urandom;if(k%101==0)rst_n=0;else rst_n=1;@(negedge clk);end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
