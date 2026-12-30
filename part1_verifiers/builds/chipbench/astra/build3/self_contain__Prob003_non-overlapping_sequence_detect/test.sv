`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst_n = '0;
reg data = '0;
wire match_ref, match_dut;
wire not_match_ref, not_match_dut;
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
RefModule  ref_model (.clk(clk), .rst_n(rst_n), .data(data), .match(match_ref), .not_match(not_match_ref));
TopModule  dut (.clk(clk), .rst_n(rst_n), .data(data), .match(match_dut), .not_match(not_match_dut));
task check;
 reg bad;
 begin
 if(checking) begin
 bad=0;
 if (match_dut !== match_ref) bad=1;
if (not_match_dut !== not_match_ref) bad=1;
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
 for(i=0;i<64;i=i+1) for(j=5;j>=0;j=j-1) begin data=(i>>j)&1;tick;end
repeat(600) begin data=rnd();tick;end
for(i=0;i<6;i=i+1) begin reset_dut;repeat(i) tick;reset_dut;for(j=5;j>=0;j=j-1) begin data=(6'b011100>>j)&1;tick;end end
 #2; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
