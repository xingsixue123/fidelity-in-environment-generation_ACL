`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst = '0;
reg d1 = '0;
reg d2 = '0;
reg sel = '0;
wire out1_ref, out1_dut;
wire out2_ref, out2_dut;
wire out3_ref, out3_dut;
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
RefModule  ref_model (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_ref), .out2(out2_ref), .out3(out3_ref));
TopModule  dut (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_dut), .out2(out2_dut), .out3(out3_dut));
task check;
 reg bad;
 begin
 if(checking) begin
 bad=0;
 if (out1_dut !== out1_ref) bad=1;
if (out2_dut !== out2_ref) bad=1;
if (out3_dut !== out3_ref) bad=1;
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
 for(i=0;i<2;i=i+1) begin sel=i;d1=1;d2=0;repeat(25) tick;d1=0;d2=1;repeat(25) tick;d1=1;repeat(25) tick;end
repeat(700) begin sel=rnd();d1=rnd();d2=rnd();tick;end
reset_dut;d1=0;d2=1;sel=0;repeat(6) tick;
 #2; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
