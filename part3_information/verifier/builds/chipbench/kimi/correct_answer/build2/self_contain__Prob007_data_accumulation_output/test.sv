`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst_n=0,valid_a=0,ready_b=0;reg[7:0]data_in=0;wire ready_a,valid_b,rready_a,rvalid_b;wire[9:0]data_out,rdata_out;
 integer errors=0,samples=0,i;
 RefModule refm(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(rready_a),.valid_b(rvalid_b),.data_out(rdata_out));TopModule dut(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(ready_a),.valid_b(valid_b),.data_out(data_out));
 always @(negedge clk)begin samples=samples+1;if({ready_a,valid_b,data_out}!=={rready_a,rvalid_b,rdata_out})errors=errors+1;end
 initial begin
  repeat(2)@(posedge clk);@(posedge clk);rst_n<=1;valid_a<=1;ready_b<=1;
  for(i=0;i<12;i=i+1)begin@(posedge clk);data_in<=i+1;end
  @(posedge clk);ready_b<=0;repeat(6)@(posedge clk);ready_b<=1;
  for(i=0;i<700;i=i+1)begin@(posedge clk);valid_a<=$urandom_range(0,3)!=0;ready_b<=$urandom_range(0,3)!=0;data_in<=$urandom;if(i==441)rst_n<=0;if(i==443)rst_n<=1;end
  repeat(3)@(posedge clk);$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#100000;$display("TIMEOUT");$finish;end
endmodule
