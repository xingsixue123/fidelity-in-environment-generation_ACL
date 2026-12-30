`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst_n=0,valid_a=0,data_a=0;wire ready_a,valid_b,rready_a,rvalid_b;wire[5:0]data_b,rdata_b;
 integer errors=0,samples=0,i;
 RefModule refm(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(rready_a),.valid_b(rvalid_b),.data_b(rdata_b));TopModule dut(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(ready_a),.valid_b(valid_b),.data_b(data_b));
 always @(negedge clk)begin samples=samples+1;if({ready_a,valid_b,data_b}!=={rready_a,rvalid_b,rdata_b})errors=errors+1;end
 initial begin
  repeat(2)@(posedge clk);@(posedge clk);valid_a<=1;data_a<=1;@(posedge clk);rst_n<=1;
  for(i=0;i<600;i=i+1)begin@(posedge clk);valid_a<=$urandom_range(0,3)!=0;data_a<=$urandom;if(i==333)rst_n<=0;if(i==335)rst_n<=1;end
  repeat(3)@(posedge clk);$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#100000;$display("TIMEOUT");$finish;end
endmodule
