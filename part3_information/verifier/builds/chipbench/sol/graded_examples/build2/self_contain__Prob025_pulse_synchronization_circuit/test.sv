`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg clk_fast=0;
reg clk_slow=0;
reg rst_n=0;
reg data_in=0;
wire data_out_ref, data_out_dut;
initial forever #5 clk_fast=~clk_fast;
initial begin #2; forever #50 clk_slow=~clk_slow; end
RefModule good(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_ref));
TopModule dut(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_dut));
task check; begin
samples=samples+1;
if (data_out_ref !== 1'bx && data_out_dut !== data_out_ref) errors=errors+1;
end endtask
always @(posedge clk_fast) begin #1; check(); end
always @(negedge clk_fast) begin #1; check(); end
always @(posedge clk_slow) begin #1; check(); end
always @(negedge clk_slow) begin #1; check(); end
initial begin
rst_n=0;
repeat(3) @(negedge clk_fast);
rst_n=1;
for(step=0;step<550;step=step+1) begin
@(negedge clk_fast);
data_in=(step%110==3);
if (step==275) begin rst_n=0; end else if(step==277) begin rst_n=1; end
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
