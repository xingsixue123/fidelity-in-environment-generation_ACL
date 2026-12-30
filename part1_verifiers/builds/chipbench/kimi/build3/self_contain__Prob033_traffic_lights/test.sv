`timescale 1ps/1ps
module tb;
  logic clk=0,rst_n,pass_request;wire[7:0]clock,rclock;wire red,yellow,green,rred,ryellow,rgreen;integer errors=0,samples=0,k;
  always #5 clk=~clk;RefModule refm(clk,rst_n,pass_request,clock,red,yellow,green);TopModule dut(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(rclock),.red(rred),.yellow(ryellow),.green(rgreen));
  always@(posedge clk or negedge rst_n)begin#1;samples=samples+1;if({clock,red,yellow,green}!=={rclock,rred,ryellow,rgreen})errors=errors+1;end
  initial begin rst_n=0;pass_request=0;@(negedge clk);rst_n=1;
    for(k=0;k<1000;k=k+1)begin pass_request=$urandom_range(0,9)==0;if(k%283==0)rst_n=0;else rst_n=1;@(negedge clk);end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
