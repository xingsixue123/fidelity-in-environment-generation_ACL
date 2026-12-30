`timescale 1ps/1ps
module tb;
  logic clk=0,rst_n,data,data_valid;wire match,rmatch;integer errors=0,samples=0,k;logic[3:0]pattern;
  always #5 clk=~clk;RefModule refm(clk,rst_n,data,data_valid,match);TopModule dut(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(rmatch));
  always@(posedge clk or negedge rst_n)begin#1;samples=samples+1;if(match!==rmatch)errors=errors+1;end
  initial begin rst_n=0;data=0;data_valid=0;@(negedge clk);rst_n=1;data_valid=1;
    pattern=4'b0110;repeat(4)begin data=pattern[3];pattern={pattern[2:0],1'b0};@(negedge clk);end data_valid=0;@(negedge clk);
    for(k=0;k<1000;k=k+1)begin data=$urandom;data_valid=$urandom_range(0,3)!=0;if(k%211==0)rst_n=0;else rst_n=1;@(negedge clk);end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
