`timescale 1ns/1ps
module tb;
reg clk_in = '0;
reg rst = '0;
wire clk_out7_ref, clk_out7_dut;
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
RefModule  ref_model (.clk_in(clk_in), .rst(rst), .clk_out7(clk_out7_ref));
TopModule  dut (.clk_in(clk_in), .rst(rst), .clk_out7(clk_out7_dut));
task check;
 reg bad;
 begin
 if(checking) begin
 bad=0;
 if (clk_out7_dut !== clk_out7_ref) bad=1;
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
 #4; check; clk_in=1; #1; check;
 #4; clk_in=0; #1; check;
 end
endtask

task reset_dut;
 begin
 rst=1; #1; rst=0; #1; checking=1; check;
 tick; tick; rst=1;
 end
endtask


initial begin
 
 reset_dut;
 for(i=0;i<7;i=i+1) begin repeat(28+i) tick;reset_dut;end repeat(140) tick;
 #2; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
