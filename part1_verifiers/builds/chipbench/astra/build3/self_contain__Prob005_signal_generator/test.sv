`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst_n = '0;
reg [1:0] wave_choice = '0;
wire [4:0] wave_ref, wave_dut;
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
RefModule  ref_model (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
TopModule  dut (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));
task check;
 reg bad;
 begin
 if(checking) begin
 bad=0;
 if (wave_dut !== wave_ref) bad=1;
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
 wave_choice=0;repeat(85) tick;
wave_choice=1;repeat(63) tick;
wave_choice=2;repeat(100) tick;
for(i=0;i<30;i=i+1) begin wave_choice=i%3;repeat(10+(i*7)%33) tick;end
for(i=0;i<3;i=i+1) begin wave_choice=i;reset_dut;repeat(90) tick;end
 #2; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
