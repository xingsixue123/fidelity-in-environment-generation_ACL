`timescale 1ns/1ps
module tb;
 reg clk=0,rst_n,read_en,write_en;reg [7:0] read_addr,write_addr;reg [3:0] write_data;wire [3:0] read_data,expected;integer errors=0,samples=0,i;always #5 clk=~clk;
 RefModule refd(clk,rst_n,read_en,write_en,read_addr,write_addr,write_data,expected);TopModule dut(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_data));
 task check;begin #1;samples=samples+1;if(read_data!==expected)errors=errors+1;end endtask
 initial begin rst_n=0;read_en=0;write_en=0;read_addr=0;write_addr=0;write_data=0;check;@(posedge clk);check;@(negedge clk)rst_n=1;
  for(i=0;i<400;i=i+1)begin @(negedge clk);read_en=$urandom;write_en=$urandom;read_addr=($urandom%8);write_addr=($urandom%8);write_data=$urandom;@(posedge clk);check;end
  @(negedge clk)rst_n=0;check;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
