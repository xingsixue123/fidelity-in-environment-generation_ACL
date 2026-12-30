`timescale 1ns/1ps
module tb;
logic clk_fast;
logic clk_slow;
logic rst_n;
logic data_in;
logic data_out_ref;
logic data_out_dut;
initial clk_fast=0; always #5 clk_fast=~clk_fast;
initial clk_slow=0; always #50 clk_slow=~clk_slow;
RefModule good(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(data_out_ref));
TopModule dut(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(data_out_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; if(data_out_ref !== 1'bx && data_out_ref !== data_out_dut) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk_fast or negedge clk_fast) begin #1; sample(); end
always @(posedge clk_slow or negedge clk_slow) begin #1; sample(); end
initial begin
rst_n=0;
data_in=0;
for(integer i=0;i<400;i=i+1) begin
  @(negedge clk_fast);
  data_in=$urandom;
  rst_n=(i<2 || (i>=200 && i<202)) ? 0 : 1;
  
data_in=(i==10 || i==11 || i==100 || i==200 || i==300);
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
