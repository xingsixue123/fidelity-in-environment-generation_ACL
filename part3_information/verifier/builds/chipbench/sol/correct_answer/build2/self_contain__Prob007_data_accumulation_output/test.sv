`timescale 1ns/1ps
module tb;
reg  clk;
reg  rst_n;
reg [7:0] data_in;
reg  valid_a;
reg  ready_b;
wire  ready_a_ref, ready_a_dut;
wire  valid_b_ref, valid_b_dut;
wire [9:0] data_out_ref, data_out_dut;
initial begin clk=0; forever #5 clk=~clk; end
RefModule ref_i(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(ready_a_ref),.valid_b(valid_b_ref),.data_out(data_out_ref));
TopModule dut_i(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(ready_a_dut),.valid_b(valid_b_dut),.data_out(data_out_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (ready_a_dut !== ready_a_ref) begin errors=errors+1; if (errors<8) $display("Mismatch ready_a at %0t: ref=%h dut=%h",$time,ready_a_ref,ready_a_dut); end
if (valid_b_dut !== valid_b_ref) begin errors=errors+1; if (errors<8) $display("Mismatch valid_b at %0t: ref=%h dut=%h",$time,valid_b_ref,valid_b_dut); end
if (data_out_dut !== data_out_ref) begin errors=errors+1; if (errors<8) $display("Mismatch data_out at %0t: ref=%h dut=%h",$time,data_out_ref,data_out_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
data_in=0;
valid_a=0;
ready_b=0;
rst_n=1;
#1;
rst_n=0;
#1; check();
repeat(3) @(posedge clk); #1; check();
@(negedge clk);
rst_n=1;
for(k=0;k<600;k=k+1) begin
@(negedge clk);
data_in=$urandom;
valid_a=(k%17<12);
ready_b=(k%17<12);
#1; check();
if (k==300) begin rst_n=0; #1; check(); end
if (k==301) begin rst_n=1; end
@(posedge clk); #1; check();
end $finish; end
endmodule
