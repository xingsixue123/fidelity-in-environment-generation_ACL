`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg clk_fast;
reg clk_slow;
reg rst_n;
reg data_in;
wire data_out_ref, data_out_dut;
initial clk_fast=0; always #5 clk_fast=~clk_fast;
initial clk_slow=0; always #50 clk_slow=~clk_slow;
RefModule good(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(data_out_ref));
TopModule dut(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(data_out_dut));
task check; begin samples=samples+1;
if (data_out_ref!==1'bx && data_out_ref !== data_out_dut) errors=errors+1;
end endtask
initial begin
rst_n=0;
data_in=0;
#1; check; repeat(3) @(negedge clk_fast);
rst_n=1;
for(i=0;i<400;i=i+1) begin
@(negedge clk_fast);
data_in=(i%150==4);
#1; check; @(posedge clk_fast); #1; check;
if(i==200) begin
rst_n=0;
#1;check;
rst_n=1;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
