`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst=0,data=0;wire flag,rflag;integer errors=0,samples=0,i;
 RefModule refm(.clk(clk),.rst(rst),.data(data),.flag(rflag));TopModule dut(.clk(clk),.rst(rst),.data(data),.flag(flag));
 always @(negedge clk)begin samples=samples+1;if(flag!==rflag)errors=errors+1;end
 initial begin
  repeat(2)@(posedge clk);@(posedge clk);rst<=1;
  repeat(4)@(posedge clk);data<=1;@(posedge clk);data<=1;
  for(i=0;i<400;i=i+1)begin@(posedge clk);data<=$urandom;if(i==222)rst<=0;if(i==224)rst<=1;end
  repeat(3)@(posedge clk);$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#100000;$display("TIMEOUT");$finish;end
endmodule
