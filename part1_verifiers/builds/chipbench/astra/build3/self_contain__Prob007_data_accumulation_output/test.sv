`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst_n = '0;
reg [7:0] data_in = '0;
reg valid_a = '0;
reg ready_b = '0;
wire ready_a_ref, ready_a_dut;
wire valid_b_ref, valid_b_dut;
wire [9:0] data_out_ref, data_out_dut;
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
RefModule  ref_model (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_out(data_out_ref));
TopModule  dut (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_out(data_out_dut));
task check;
 reg bad;
 begin
 if(checking) begin
 bad=0;
 if (ready_a_dut !== ready_a_ref) bad=1;
if (valid_b_dut !== valid_b_ref) bad=1;
if (data_out_dut !== data_out_ref) bad=1;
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
 valid_a=1;ready_b=1;data_in=255;repeat(20) tick;
ready_b=0;repeat(12) tick;ready_b=1;repeat(12) tick;
repeat(1200) begin data_in=rnd();valid_a=rnd()%4!=0;ready_b=rnd()%3!=0;tick;end
ready_b=0;valid_a=1;repeat(12) tick;reset_dut;ready_b=1;repeat(12) tick;
 #2; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
