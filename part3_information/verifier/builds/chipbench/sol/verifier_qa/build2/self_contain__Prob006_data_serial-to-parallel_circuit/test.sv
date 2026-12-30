`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg clk;
reg rst_n;
reg valid_a;
reg data_a;
wire ready_a_ref, ready_a_dut;
wire valid_b_ref, valid_b_dut;
wire [5:0] data_b_ref, data_b_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(ready_a_ref),.valid_b(valid_b_ref),.data_b(data_b_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(ready_a_dut),.valid_b(valid_b_dut),.data_b(data_b_dut));
task check; begin samples=samples+1;
if (ready_a_ref!==1'bx && ready_a_ref !== ready_a_dut) errors=errors+1;
if (valid_b_ref!==1'bx && valid_b_ref !== valid_b_dut) errors=errors+1;
for(j=0;j<6;j=j+1) if(data_b_ref[j]!==1'bx && data_b_ref[j]!==data_b_dut[j]) errors=errors+1;
end endtask
initial begin
rst_n=0;
valid_a=0;
data_a=0;
#1; check; repeat(3) @(negedge clk);
rst_n=1;
for(i=0;i<500;i=i+1) begin
@(negedge clk);
valid_a=($urandom % 2);
data_a=($urandom % 2);
#1; check; @(posedge clk); #1; check;
if(i==250) begin
rst_n=0;
#1;check;
rst_n=1;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
