`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst_n = '0;
reg set = '0;
reg [3:0] set_num = '0;
wire zero_ref, zero_dut;
wire [3:0] number_ref, number_dut;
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
RefModule  ref_model (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_ref), .number(number_ref));
TopModule  dut (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_dut), .number(number_dut));
task check;
 reg bad;
 begin
 if(checking) begin
 bad=0;
 if (zero_dut !== zero_ref) bad=1;
if (number_dut !== number_ref) bad=1;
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
 repeat(40) tick;
for(i=0;i<16;i=i+1) begin set=1;set_num=i;tick;set=0;repeat(3) tick;end
repeat(600) begin set=(rnd()%4==0);set_num=rnd();tick;end
set=1;set_num=15;reset_dut;repeat(4) tick;set=0;repeat(40) tick;
 #2; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
