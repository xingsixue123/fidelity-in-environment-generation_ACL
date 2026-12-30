`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst_n=0,data=0,data_valid=0;wire match,rmatch;integer errors=0,samples=0,i,j;reg[3:0]seq;
 RefModule refm(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(rmatch));TopModule dut(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(match));
 always @(negedge clk)begin samples=samples+1;if(match!==rmatch)errors=errors+1;end
 initial begin
  seq=4'b0110;repeat(2)@(posedge clk);@(posedge clk);rst_n<=1;
  for(j=0;j<4;j=j+1)begin for(i=3;i>=0;i=i-1)begin@(posedge clk);data_valid<=1;data<=seq[i];end @(posedge clk);data_valid<=0;repeat(2)@(posedge clk);end
  for(i=0;i<700;i=i+1)begin@(posedge clk);data_valid<=$urandom_range(0,3)!=0;data<=$urandom;if(i==455)rst_n<=0;if(i==457)rst_n<=1;end
  repeat(3)@(posedge clk);$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#100000;$display("TIMEOUT");$finish;end
endmodule
