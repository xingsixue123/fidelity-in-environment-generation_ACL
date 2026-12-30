`timescale 1ps/1ps
module tb;
  logic clk=0,rst_n,set;logic[3:0]set_num;wire zero,rzero;wire[3:0]number,rnumber;integer errors=0,samples=0,k;
  always #5 clk=~clk;RefModule refm(clk,rst_n,set,set_num,zero,number);TopModule dut(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(rzero),.number(rnumber));
  always@(posedge clk or negedge rst_n)begin#1;samples=samples+1;if({zero,number}!=={rzero,rnumber})errors=errors+1;end
  initial begin rst_n=0;set=0;set_num=0;@(negedge clk);rst_n=1;
    for(k=0;k<1000;k=k+1)begin set=$urandom_range(0,5)==0;set_num=$urandom;if(k%173==0)rst_n=0;else rst_n=1;@(negedge clk);end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
