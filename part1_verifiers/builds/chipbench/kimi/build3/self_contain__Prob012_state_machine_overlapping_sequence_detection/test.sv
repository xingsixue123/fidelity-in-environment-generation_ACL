`timescale 1ps/1ps
module tb;
  logic clk=0,rst,data;wire flag,rflag;integer errors=0,samples=0,k;logic[7:0]pattern;
  always #5 clk=~clk;RefModule refm(clk,rst,data,flag);TopModule dut(.clk(clk),.rst(rst),.data(data),.flag(rflag));
  always@(posedge clk or negedge rst)begin#1;samples=samples+1;if(flag!==rflag)errors=errors+1;end
  initial begin rst=0;data=0;@(negedge clk);rst=1;pattern=8'b10110111;
    repeat(8)begin data=pattern[7];pattern={pattern[6:0],1'b0};@(negedge clk);end
    for(k=0;k<1000;k=k+1)begin data=$urandom;if(k%179==0)rst=0;else rst=1;@(negedge clk);end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
