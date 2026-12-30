`timescale 1ns/1ps
module tb;
logic clk;
logic rst_n;
logic [9:0] money;
logic set;
logic boost;
logic [9:0] remain_ref;
logic yellow_ref;
logic red_ref;
logic [9:0] remain_dut;
logic yellow_dut;
logic red_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(remain_ref),.yellow(yellow_ref),.red(red_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(remain_dut),.yellow(yellow_dut),.red(red_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; for(int k=0;k<10;k=k+1) if(remain_ref[k] !== 1'bx && remain_ref[k] !== remain_dut[k]) bad=1;
if(yellow_ref !== 1'bx && yellow_ref !== yellow_dut) bad=1;
if(red_ref !== 1'bx && red_ref !== red_dut) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst_n=0;
money=0; set=0; boost=0;
for(integer i=0;i<500;i=i+1) begin
  @(negedge clk);
  money=$urandom;
set=$urandom;
boost=$urandom;
  rst_n=(i<2 || (i>=250 && i<252)) ? 0 : 1;
  
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
