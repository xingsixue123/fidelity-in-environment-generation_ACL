`timescale 1ns/1ps
module tb;
reg clk_fast=0; always #5 clk_fast=~clk_fast;
reg clk_slow=0; always #50 clk_slow=~clk_slow;
reg rst_n=0;
reg data_in=0;
wire data_out_r,data_out_c;
integer errors=0,samples=0;
RefModule r(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(data_out_r));
TopModule dut(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(data_out_c));
task check;begin samples=samples+1;if((data_out_r !== data_out_c)) errors=errors+1;end endtask
always @(posedge clk_fast) begin #1; if(testing) check();end
always @(negedge clk_fast) begin #1; if(testing) check();end
always @(posedge clk_slow) begin #1; if(testing) check();end
reg testing=0;integer i;
initial begin
repeat(3) @(negedge clk_fast);
rst_n=1;
testing=1;
for(i=0;i<500;i=i+1) begin
@(negedge clk_fast);
data_in=(i%120)==2;
if(i==250) begin rst_n=0;#1;check();#1;rst_n=1; end
end
repeat(3) @(negedge clk_fast);
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
