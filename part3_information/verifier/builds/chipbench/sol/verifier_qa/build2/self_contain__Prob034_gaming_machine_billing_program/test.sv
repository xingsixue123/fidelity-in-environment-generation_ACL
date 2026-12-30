`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg clk;
reg rst_n;
reg [9:0] money;
reg set;
reg boost;
wire [9:0] remain_ref, remain_dut;
wire yellow_ref, yellow_dut;
wire red_ref, red_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(remain_ref),.yellow(yellow_ref),.red(red_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(remain_dut),.yellow(yellow_dut),.red(red_dut));
task check; begin samples=samples+1;
for(j=0;j<10;j=j+1) if(remain_ref[j]!==1'bx && remain_ref[j]!==remain_dut[j]) errors=errors+1;
if (yellow_ref!==1'bx && yellow_ref !== yellow_dut) errors=errors+1;
if (red_ref!==1'bx && red_ref !== red_dut) errors=errors+1;
end endtask
initial begin
rst_n=0;
money=0;
set=0;
boost=0;
#1; check; repeat(3) @(negedge clk);
rst_n=1;
for(i=0;i<1500;i=i+1) begin
@(negedge clk);
money=$urandom;
set=($urandom % 2);
boost=($urandom % 2);
#1; check; @(posedge clk); #1; check;
if(i==750) begin
rst_n=0;
#1;check;
rst_n=1;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
