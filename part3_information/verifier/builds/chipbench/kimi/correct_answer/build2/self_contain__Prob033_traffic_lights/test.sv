`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst_n=0,pass_request=0;wire[7:0]clock,rclock;wire red,yellow,green,rred,ryellow,rgreen;integer errors=0,samples=0,i;
 RefModule refm(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(rclock),.red(rred),.yellow(ryellow),.green(rgreen));TopModule dut(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock),.red(red),.yellow(yellow),.green(green));
 always @(negedge clk)begin samples=samples+1;if({clock,red,yellow,green}!=={rclock,rred,ryellow,rgreen})errors=errors+1;end
 initial begin
  repeat(2)@(posedge clk);@(posedge clk);rst_n<=1;
  repeat(90)@(posedge clk);pass_request<=1;repeat(3)@(posedge clk);pass_request<=0;
  for(i=0;i<500;i=i+1)begin@(posedge clk);pass_request<=$urandom_range(0,9)==0;if(i==333)rst_n<=0;if(i==335)rst_n<=1;end
  repeat(3)@(posedge clk);$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#100000;$display("TIMEOUT");$finish;end
endmodule
