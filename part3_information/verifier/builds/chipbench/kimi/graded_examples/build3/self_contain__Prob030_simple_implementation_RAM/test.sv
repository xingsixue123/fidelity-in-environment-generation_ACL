`timescale 1ns/1ps
module tb;
reg rst_n,read_en,write_en; reg [7:0] read_addr,write_addr; reg [3:0] write_data;
wire [3:0] read_data_ref,read_data_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.clk(clk),.read_data(read_data_ref));
TopModule dut(.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.clk(clk),.read_data(read_data_dut));
task sample;begin #1;samples=samples+1;if({read_data_ref} !== {read_data_dut}) errors=errors+1;end endtask
task tick;begin @(posedge clk);sample;end endtask
initial begin
  rst_n=0;read_en=0;write_en=0;read_addr=0;write_addr=0;write_data=0;
  repeat(2) tick;@(negedge clk);rst_n=1;
  for(i=0;i<8;i=i+1) begin write_en=0;read_en=1;read_addr=i;tick;@(negedge clk);end
  for(i=0;i<8;i=i+1) begin write_en=1;write_addr=i;write_data=$urandom;tick;@(negedge clk);end
  for(i=0;i<8;i=i+2) begin write_en=0;read_en=1;read_addr=i;tick;@(negedge clk);end
  for(i=0;i<500;i=i+1) begin read_en=$urandom;write_en=$urandom;read_addr=$urandom%8;write_addr=$urandom%8;write_data=$urandom;tick;@(negedge clk);end
  rst_n=0;#1 sample;$finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
