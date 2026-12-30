`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
reg clk_fast;
reg clk_slow;
reg rst_n;
reg data_in;
wire data_out_ref, data_out_dut;
initial clk_fast=0;
always #5 clk_fast=~clk_fast;
initial clk_slow=0;
always #50 clk_slow=~clk_slow;
RefModule u_ref (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_ref));
TopModule u_dut (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_dut));
task check; begin
samples=samples+1;
if ((data_out_dut !== data_out_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
rst_n = 1'b1;
data_in=0;
#2;
rst_n = 1'b0;
repeat (4) @(negedge clk_fast);
#1; check();
rst_n = 1'b1;
for(i=0;i<1000;i=i+1) begin
@(negedge clk_fast);
data_in=(i==20 || i==420 || i==820);
#1; check();
@(posedge clk_fast);
#2; check();
if (i==130) begin
rst_n = 1'b0;
#1; check();
@(posedge clk_fast); #2; check();
rst_n = 1'b1;
end
end
#10; $finish;
end
endmodule
