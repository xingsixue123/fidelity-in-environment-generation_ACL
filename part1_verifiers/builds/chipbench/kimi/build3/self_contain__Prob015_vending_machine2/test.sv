`timescale 1ps/1ps
module tb;
  logic clk=0,rst,d1,d2,sel;wire out1,out2,out3,rout1,rout2,rout3;integer errors=0,samples=0,k;
  always #5 clk=~clk;RefModule refm(clk,rst,d1,d2,sel,out1,out2,out3);TopModule dut(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(rout1),.out2(rout2),.out3(rout3));
  always@(posedge clk or negedge clk or negedge rst)begin#1;samples=samples+1;if({out1,out2,out3}!=={rout1,rout2,rout3})errors=errors+1;end
  initial begin rst=0;d1=0;d2=0;sel=0;@(negedge clk);rst=1;
    repeat(3)begin d1=1;@(negedge clk);end d1=0;sel=$urandom;@(negedge clk);
    for(k=0;k<1000;k=k+1)begin d1=$urandom_range(0,3)==0;d2=$urandom_range(0,3)==0;sel=$urandom;if(k%167==0)rst=0;else rst=1;@(negedge clk);end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
