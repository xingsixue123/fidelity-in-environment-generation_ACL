`timescale 1ps/1ps
module tb;
  logic clk=0,rst_n,set,boost;logic[9:0]money;wire[9:0]remain,rremain;wire yellow,red,ryellow,rred;integer errors=0,samples=0,k;
  always #5 clk=~clk;RefModule refm(clk,rst_n,money,set,boost,remain,yellow,red);TopModule dut(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(rremain),.yellow(ryellow),.red(rred));
  always@(posedge clk or negedge rst_n)begin#1;samples=samples+1;if({remain,yellow,red}!=={rremain,ryellow,rred})errors=errors+1;end
  initial begin rst_n=0;money=0;set=0;boost=0;@(negedge clk);rst_n=1;set=1;money=15;@(negedge clk);set=0;
    for(k=0;k<1000;k=k+1)begin set=$urandom_range(0,7)==0;money=$urandom;boost=$urandom;if(k%191==0)rst_n=0;else rst_n=1;@(negedge clk);end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
