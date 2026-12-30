`timescale 1ns/1ps
module tb;
reg  clk;
reg  rst_n;
reg  read_en;
reg  write_en;
reg [7:0] read_addr;
reg [7:0] write_addr;
reg [3:0] write_data;
wire [3:0] read_data_ref, read_data_dut;
initial begin clk=0; forever #5 clk=~clk; end
RefModule ref_i(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_data_ref));
TopModule dut_i(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_data_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (read_data_dut !== read_data_ref) begin errors=errors+1; if (errors<8) $display("Mismatch read_data at %0t: ref=%h dut=%h",$time,read_data_ref,read_data_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
read_en=0;
write_en=0;
read_addr=0;
write_addr=0;
write_data=0;
rst_n=1;
#1;
rst_n=0;
#1; check();
repeat(3) @(posedge clk); #1; check();
@(negedge clk);
rst_n=1;
for(k=0;k<600;k=k+1) begin
@(negedge clk);
read_en=(k%5!=2);
write_en=(k%3==0);
read_addr=(k%12);
write_addr=((k/2)%12);
write_data=$urandom;
#1; check();
if (k==300) begin rst_n=0; #1; check(); end
if (k==301) begin rst_n=1; end
@(posedge clk); #1; check();
end $finish; end
endmodule
