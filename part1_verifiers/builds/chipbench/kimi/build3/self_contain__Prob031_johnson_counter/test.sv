`timescale 1ps/1ps
module tb;
  logic clk=0,rst_n;wire[3:0]Q,rQ;integer errors=0,samples=0,k;
  always #5 clk=~clk;RefModule refm(clk,rst_n,Q);TopModule dut(.clk(clk),.rst_n(rst_n),.Q(rQ));
  always@(posedge clk or negedge rst_n)begin#1;samples=samples+1;if(Q!==rQ)errors=errors+1;end
  initial begin rst_n=0;@(negedge clk);rst_n=1;for(k=0;k<200;k=k+1)begin if(k%53==0)rst_n=0;else rst_n=1;@(negedge clk);end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
