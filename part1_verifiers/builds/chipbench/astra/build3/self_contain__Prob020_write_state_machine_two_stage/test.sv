`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst = '0;
reg data = '0;
wire flag_ref, flag_dut;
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
RefModule  ref_model (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
TopModule  dut (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));
task check;
 reg bad;
 begin
 if(checking) begin
 bad=0;
 if (flag_dut !== flag_ref) bad=1;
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
 rst=1; #1; rst=0; #1; checking=1; check;
 tick; tick; rst=1;
 end
endtask


initial begin
 
 reset_dut;
 data=1;repeat(24) tick; data=0;repeat(10) tick;
repeat(600) begin data=rnd();tick;end
reset_dut;data=1;repeat(4) tick;#1;rst=0;#1;check;rst=1;repeat(8) tick;
 #2; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
