`timescale 1ns/1ps
module tb;
reg  clk;
reg  rst_n;
reg [9:0] money;
reg  set;
reg  boost;
wire [9:0] remain_ref, remain_dut;
wire  yellow_ref, yellow_dut;
wire  red_ref, red_dut;
initial begin clk=0; forever #5 clk=~clk; end
RefModule ref_i(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(remain_ref),.yellow(yellow_ref),.red(red_ref));
TopModule dut_i(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(remain_dut),.yellow(yellow_dut),.red(red_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (remain_dut !== remain_ref) begin errors=errors+1; if (errors<8) $display("Mismatch remain at %0t: ref=%h dut=%h",$time,remain_ref,remain_dut); end
if (yellow_dut !== yellow_ref) begin errors=errors+1; if (errors<8) $display("Mismatch yellow at %0t: ref=%h dut=%h",$time,yellow_ref,yellow_dut); end
if (red_dut !== red_ref) begin errors=errors+1; if (errors<8) $display("Mismatch red at %0t: ref=%h dut=%h",$time,red_ref,red_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
money=0;
set=0;
boost=0;
rst_n=1;
#1;
rst_n=0;
#1; check();
repeat(3) @(posedge clk); #1; check();
@(negedge clk);
rst_n=1;
for(k=0;k<600;k=k+1) begin
@(negedge clk);
money=$urandom;
set=(k%19==0);
boost=(k/11)%2;
#1; check();
if (k==300) begin rst_n=0; #1; check(); end
if (k==301) begin rst_n=1; end
@(posedge clk); #1; check();
end $finish; end
endmodule
