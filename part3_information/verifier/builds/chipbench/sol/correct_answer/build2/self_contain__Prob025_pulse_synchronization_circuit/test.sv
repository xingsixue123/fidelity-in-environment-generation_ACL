`timescale 1ns/1ps
module tb;
reg  clk_fast;
reg  clk_slow;
reg  rst_n;
reg  data_in;
wire  data_out_ref, data_out_dut;
initial begin clk_fast=0; forever #5 clk_fast=~clk_fast; end
initial begin clk_slow=0; forever #50 clk_slow=~clk_slow; end
RefModule ref_i(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(data_out_ref));
TopModule dut_i(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(data_out_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (data_out_dut !== data_out_ref) begin errors=errors+1; if (errors<8) $display("Mismatch data_out at %0t: ref=%h dut=%h",$time,data_out_ref,data_out_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
always @(posedge clk_slow) begin #1; check(); end
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
data_in=0;
rst_n=1;
#1;
rst_n=0;
#1; check();
repeat(3) @(posedge clk_fast); #1; check();
@(negedge clk_fast);
rst_n=1;
for(k=0;k<600;k=k+1) begin
@(negedge clk_fast);
data_in=(k%80==7);
#1; check();
if (k==300) begin rst_n=0; #1; check(); end
if (k==301) begin rst_n=1; end
@(posedge clk_fast); #1; check();
#3; check();
end $finish; end
endmodule
