`timescale 1ns/1ps
module tb;
reg  clk;
reg  rst_n;
reg  valid_a;
reg  data_a;
wire  ready_a_ref, ready_a_dut;
wire  valid_b_ref, valid_b_dut;
wire [5:0] data_b_ref, data_b_dut;
initial begin clk=0; forever #5 clk=~clk; end
RefModule ref_i(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(ready_a_ref),.valid_b(valid_b_ref),.data_b(data_b_ref));
TopModule dut_i(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(ready_a_dut),.valid_b(valid_b_dut),.data_b(data_b_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (ready_a_dut !== ready_a_ref) begin errors=errors+1; if (errors<8) $display("Mismatch ready_a at %0t: ref=%h dut=%h",$time,ready_a_ref,ready_a_dut); end
if (valid_b_dut !== valid_b_ref) begin errors=errors+1; if (errors<8) $display("Mismatch valid_b at %0t: ref=%h dut=%h",$time,valid_b_ref,valid_b_dut); end
if (data_b_dut !== data_b_ref) begin errors=errors+1; if (errors<8) $display("Mismatch data_b at %0t: ref=%h dut=%h",$time,data_b_ref,data_b_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
valid_a=0;
data_a=0;
rst_n=1;
#1;
rst_n=0;
#1; check();
repeat(3) @(posedge clk); #1; check();
@(negedge clk);
rst_n=1;
for(k=0;k<600;k=k+1) begin
@(negedge clk);
valid_a=(k%17<12);
data_a=$urandom;
#1; check();
if (k==300) begin rst_n=0; #1; check(); end
if (k==301) begin rst_n=1; end
@(posedge clk); #1; check();
end $finish; end
endmodule
