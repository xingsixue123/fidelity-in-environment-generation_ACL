`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst_n=0,read_en=0,write_en=0;reg[7:0]read_addr=0,write_addr=0;reg[3:0]write_data=0;wire[3:0]read_data,rread_data;
 integer errors=0,samples=0,i,j;
 RefModule refm(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(rread_data));TopModule dut(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_data));
 always @(negedge clk)begin samples=samples+1;if(read_data!==rread_data)errors=errors+1;end
 initial begin
  repeat(2)@(posedge clk);@(posedge clk);rst_n<=1;read_en<=1;
  for(i=0;i<8;i=i+1)begin@(posedge clk);write_en<=1;write_addr<=i;write_data<=i*3+1;read_addr<=i;end
  for(i=0;i<8;i=i+1)begin@(posedge clk);write_en<=0;read_addr<=7-i;end
  for(i=0;i<8;i=i+1)begin@(posedge clk);write_en<=1;write_addr<=i;read_addr<=i;write_data<=15-i;end
  for(i=0;i<300;i=i+1)begin@(posedge clk);write_en<=$urandom;read_en<=$urandom_range(0,3)!=0;write_addr<=$urandom;read_addr<=$urandom;write_data<=$urandom;if(i==177)rst_n<=0;if(i==179)rst_n<=1;end
  repeat(3)@(posedge clk);$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#100000;$display("TIMEOUT");$finish;end
endmodule
