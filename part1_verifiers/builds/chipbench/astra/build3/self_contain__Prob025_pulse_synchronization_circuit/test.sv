`timescale 1ns/1ps
module tb;
reg clk_fast = '0;
reg clk_slow = '0;
reg rst_n = '0;
reg data_in = '0;
wire data_out_ref, data_out_dut;
integer errors=0, samples=0;
integer i,j,k,t;
reg checking=0;
reg [31:0] random_state=32'h7139ac4d;
function [31:0] rnd;
 begin
 random_state=random_state^(random_state<<13);
 random_state=random_state^(random_state>>17);
 random_state=random_state^(random_state<<5);
 rnd=random_state;
 end
endfunction
RefModule  ref_model (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_ref));
TopModule  dut (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_dut));
task check;
 reg bad;
 begin
 if(checking) begin
 bad=0;
 if (data_out_dut !== data_out_ref) bad=1;
 samples=samples+1;
 if(bad) begin
 errors=errors+1;
 if(errors<=8) $display("Mismatch at %0t", $time);
 end
 end
 end
endtask


always #5 clk_fast=~clk_fast;
initial begin #2;forever #50 clk_slow=~clk_slow;end
always @(posedge clk_fast or negedge clk_fast or posedge clk_slow or negedge clk_slow) begin #1;check;end
initial begin
 
 
 rst_n=1;#2;rst_n=0;#2;checking=1;check;#19;rst_n=1;
for(i=0;i<80;i=i+1) begin
repeat(40+rnd()%20) @(negedge clk_fast);
#1;data_in=1;@(negedge clk_fast);#1;data_in=0;
end
repeat(50) @(negedge clk_fast);
data_in=1;@(negedge clk_fast);#1;data_in=0;#2;rst_n=0;#2;check;#13;rst_n=1;
repeat(50) @(negedge clk_fast);
 #2; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
