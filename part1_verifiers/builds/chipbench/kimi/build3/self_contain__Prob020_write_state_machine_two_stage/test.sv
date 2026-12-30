`timescale 1ps/1ps
module tb;
  logic clk=0,rst,data;wire flag,rflag;integer errors=0,samples=0,k;
  always #5 clk=~clk;RefModule refm(clk,rst,data,flag);TopModule dut(.clk(clk),.rst(rst),.data(data),.flag(rflag));
  always@(posedge clk or negedge rst)begin#1;samples=samples+1;if(flag!==rflag)errors=errors+1;end
  initial begin rst=0;data=0;@(negedge clk);rst=1;data=1;repeat(4)@(negedge clk);data=0;@(negedge clk);
    for(k=0;k<1000;k=k+1)begin data=$urandom;if(k%193==0)rst=0;else rst=1;@(negedge clk);end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
