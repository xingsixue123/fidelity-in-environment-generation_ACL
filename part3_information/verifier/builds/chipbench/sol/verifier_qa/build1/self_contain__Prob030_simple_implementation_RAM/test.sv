`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk;
reg rst_n;
reg read_en;
reg write_en;
reg [7:0] read_addr;
reg [7:0] write_addr;
reg [3:0] write_data;
wire [3:0] read_data_ref, read_data_dut;
RefModule u_ref(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_data_ref));
TopModule u_dut(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_data_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) for(j=0;j<4;j=j+1) if(read_data_ref[j] !== 1'bx && read_data_ref[j] !== read_data_dut[j]) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task step; begin #4 clk=1;#1;check;#4 clk=0;#1;check;end endtask
initial begin
clk=0;
rst_n=0;
read_en=0;
write_en=0;
read_addr=0;
write_addr=0;
write_data=0;
step;step;
rst_n=1;
#1;check;
read_en=1;write_en=0;for(integer k=0;k<8;k=k+1) begin read_addr=k;step;end for(integer k=0;k<8;k=k+1) begin write_en=1;write_addr=k;write_data=k+4;read_addr=k;step;end write_en=0;for(integer k=0;k<8;k=k+1) begin read_addr=k;step;end repeat(200) begin read_addr=$urandom_range(0,7);write_addr=read_addr;write_data=$urandom;read_en=$urandom;write_en=$urandom;step;end
repeat(400) begin
read_en=$urandom;
write_en=$urandom;
read_addr=$urandom_range(0,7);
write_addr=$urandom_range(0,7);
write_data=$urandom;
step;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
