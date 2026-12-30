`timescale 1ns/1ps
module tb;
  reg clk=0;always #5 clk=~clk;reg rst_n,data;wire match,not_match,rmatch,rnot_match;integer errors=0,samples=0,i,j;
  reg [5:0] pattern=6'b011100;
  RefModule refdut(.clk(clk),.rst_n(rst_n),.data(data),.match(rmatch),.not_match(rnot_match));TopModule dut(.*);
  task tick;begin @(posedge clk);#1;samples=samples+1;if({match,not_match}!=={rmatch,rnot_match})errors=errors+1;end endtask
  initial begin rst_n=0;data=0;#1;samples=samples+1;if({match,not_match}!=={rmatch,rnot_match})errors=errors+1;tick;rst_n=1;
    for(j=0;j<3;j=j+1)begin for(i=5;i>=0;i=i-1)begin data=pattern[i]^(j==1&&i==2);tick;end end
    for(i=0;i<500;i=i+1)begin data=$urandom;if(i%97==0)rst_n=0;else if(i%97==2)rst_n=1;tick;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
