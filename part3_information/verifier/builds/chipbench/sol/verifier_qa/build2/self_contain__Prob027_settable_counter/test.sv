`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg clk;
reg rst_n;
reg set;
reg [3:0] set_num;
wire zero_ref, zero_dut;
wire [3:0] number_ref, number_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(zero_ref),.number(number_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(zero_dut),.number(number_dut));
task check; begin samples=samples+1;
if (zero_ref!==1'bx && zero_ref !== zero_dut) errors=errors+1;
for(j=0;j<4;j=j+1) if(number_ref[j]!==1'bx && number_ref[j]!==number_dut[j]) errors=errors+1;
end endtask
initial begin
rst_n=0;
set=0;
set_num=0;
#1; check; repeat(3) @(negedge clk);
rst_n=1;
for(i=0;i<500;i=i+1) begin
@(negedge clk);
set=($urandom % 2);
set_num=$urandom;
#1; check; @(posedge clk); #1; check;
if(i==250) begin
rst_n=0;
#1;check;
rst_n=1;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
