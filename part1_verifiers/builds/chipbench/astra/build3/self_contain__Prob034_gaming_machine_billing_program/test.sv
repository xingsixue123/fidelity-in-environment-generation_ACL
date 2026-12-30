`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst_n = '0;
reg [9:0] money = '0;
reg set = '0;
reg boost = '0;
wire [9:0] remain_ref, remain_dut;
wire yellow_ref, yellow_dut;
wire red_ref, red_dut;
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
RefModule  ref_model (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(remain_ref), .yellow(yellow_ref), .red(red_ref));
TopModule  dut (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(remain_dut), .yellow(yellow_dut), .red(red_dut));
task check;
 reg bad;
 begin
 if(checking) begin
 bad=0;
 if (remain_dut !== remain_ref) bad=1;
if (yellow_dut !== yellow_ref) bad=1;
if (red_dut !== red_ref) bad=1;
 samples=samples+1;
 if(bad) begin
 errors=errors+1;
 if(errors<=8) $display("Mismatch at %0t", $time);
 end
 end
 end
endtask
task tick;
 begin
 #4; check; clk=1; #1; check;
 #4; clk=0; #1; check;
 end
endtask

task reset_dut;
 begin
 rst_n=1; #1; rst_n=0; #1; checking=1; check;
 tick; tick; rst_n=1;
 end
endtask


initial begin
 
 reset_dut;
 tick;
for(i=0;i<16;i=i+1) begin set=1;money=i;boost=i%2;tick;set=0;repeat(20) tick;end
set=1;money=1023;tick;money=2;tick;set=0;repeat(12) tick;
repeat(800) begin set=rnd()%5==0;money=rnd();boost=rnd();tick;end
reset_dut;set=0;boost=1;repeat(4) tick;
 #2; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
