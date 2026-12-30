`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk=0;
reg rst_n=0;
reg [9:0] money=0;
reg set=0;
reg boost=0;
wire [9:0] remain_r,remain_d;
wire yellow_r,yellow_d;
wire red_r,red_d;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(remain_r),.yellow(yellow_r),.red(red_r));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(remain_d),.yellow(yellow_d),.red(red_d));
always #5 clk=~clk;
task check; begin samples=samples+1; if((remain_r !== remain_d) || (yellow_r !== yellow_d) || (red_r !== red_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "self_contain__Prob034_gaming_machine_billing_program",$time);end end endtask
initial rst_n=0;
integer k; initial begin
#2; check; #18;
rst_n=1;
money=0;
set=0;
boost=0;
for(k=0;k<450;k=k+1) begin @(negedge clk); #1;
money=$random;
set=$random;
boost=$random;
if(k%137==136) rst_n=0; else rst_n=1;
#2; check; @(posedge clk); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
