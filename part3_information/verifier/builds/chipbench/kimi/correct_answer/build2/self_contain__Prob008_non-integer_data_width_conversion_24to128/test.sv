`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst_n=0,valid_in=0;reg[23:0]data_in=0;wire valid_out,rvalid_out;wire[127:0]data_out,rdata_out;
 integer errors=0,samples=0,i;
 RefModule refm(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(rvalid_out),.data_out(rdata_out));TopModule dut(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(valid_out),.data_out(data_out));
 always @(negedge clk)begin samples=samples+1;if({valid_out,data_out}!=={rvalid_out,rdata_out})errors=errors+1;end
 initial begin
  repeat(2)@(posedge clk);@(posedge clk);rst_n<=1;valid_in<=1;
  for(i=0;i<40;i=i+1)begin@(posedge clk);data_in<=i*24'h12345+24'ha5;end
  for(i=0;i<500;i=i+1)begin@(posedge clk);valid_in<=$urandom_range(0,3)!=0;data_in<=$urandom;if(i==301)rst_n<=0;if(i==302)rst_n<=1;end
  repeat(3)@(posedge clk);$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#100000;$display("TIMEOUT");$finish;end
endmodule
