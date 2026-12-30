`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg clk;
reg rst_n;
reg [7:0] data_in;
reg valid_a;
reg ready_b;
wire ready_a_ref, ready_a_dut;
wire valid_b_ref, valid_b_dut;
wire [9:0] data_out_ref, data_out_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(ready_a_ref),.valid_b(valid_b_ref),.data_out(data_out_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(ready_a_dut),.valid_b(valid_b_dut),.data_out(data_out_dut));
task check; begin samples=samples+1;
if (ready_a_ref!==1'bx && ready_a_ref !== ready_a_dut) errors=errors+1;
if (valid_b_ref!==1'bx && valid_b_ref !== valid_b_dut) errors=errors+1;
for(j=0;j<10;j=j+1) if(data_out_ref[j]!==1'bx && data_out_ref[j]!==data_out_dut[j]) errors=errors+1;
end endtask
initial begin
rst_n=0;
data_in=0;
valid_a=0;
ready_b=0;
#1; check; repeat(3) @(negedge clk);
rst_n=1;
for(i=0;i<500;i=i+1) begin
@(negedge clk);
data_in=$urandom;
valid_a=($urandom % 2);
ready_b=($urandom % 2);
#1; check; @(posedge clk); #1; check;
if(i==250) begin
rst_n=0;
#1;check;
rst_n=1;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
