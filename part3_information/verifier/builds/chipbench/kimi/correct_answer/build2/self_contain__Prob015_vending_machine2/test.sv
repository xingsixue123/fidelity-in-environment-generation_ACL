`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst=0,d1=0,d2=0,sel=0;wire out1,out2,out3,rout1,rout2,rout3;integer errors=0,samples=0,i;
 RefModule refm(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(rout1),.out2(rout2),.out3(rout3));TopModule dut(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1),.out2(out2),.out3(out3));
 always @(negedge clk)begin samples=samples+1;if({out1,out2,out3}!=={rout1,rout2,rout3})errors=errors+1;end
 initial begin
  repeat(2)@(posedge clk);@(posedge clk);rst<=1;
  repeat(3)begin@(posedge clk);d1<=1;d2<=0;sel<=0;end @(posedge clk);d1<=0;
  repeat(4)begin@(posedge clk);d1<=0;d2<=1;sel<=1;end @(posedge clk);d2<=0;
  for(i=0;i<600;i=i+1)begin@(posedge clk);d1<=$urandom_range(0,3)==0;d2<=$urandom_range(0,3)==0;sel<=$urandom;if(i==377)rst<=0;if(i==379)rst<=1;end
  repeat(3)@(posedge clk);$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#100000;$display("TIMEOUT");$finish;end
endmodule
