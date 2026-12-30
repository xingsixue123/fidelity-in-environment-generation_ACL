`timescale 1ns/1ps
module tb;
reg clk=0; always #5 clk=~clk;
reg rst_n=0;
reg [9:0] money=0;
reg set=0;
reg boost=0;
wire [9:0] remain_r,remain_c;
wire yellow_r,yellow_c;
wire red_r,red_c;
integer errors=0,samples=0;
RefModule r(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(remain_r),.yellow(yellow_r),.red(red_r));
TopModule dut(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(remain_c),.yellow(yellow_c),.red(red_c));
task check;begin samples=samples+1;if((remain_r !== remain_c) || (yellow_r !== yellow_c) || (red_r !== red_c)) errors=errors+1;end endtask
always @(posedge clk) begin #1; if(testing) check();end
always @(negedge clk) begin #1; if(testing) check();end
reg testing=0;integer i;
initial begin
repeat(3) @(negedge clk);
rst_n=1;
testing=1;
for(i=0;i<500;i=i+1) begin
@(negedge clk);
money=$urandom;
set=$urandom;
boost=$urandom;
if(i==250) begin rst_n=0;#1;check();#1;rst_n=1; end
end
repeat(3) @(negedge clk);
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
