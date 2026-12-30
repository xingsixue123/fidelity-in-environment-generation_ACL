`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk;
reg rst_n;
reg [1:0] wave_choice;
wire [4:0] wave_ref, wave_dut;
RefModule u_ref(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave_ref));
TopModule u_dut(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) for(j=0;j<5;j=j+1) if(wave_ref[j] !== 1'bx && wave_ref[j] !== wave_dut[j]) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task step; begin #4 clk=1;#1;check;#4 clk=0;#1;check;end endtask
initial begin
clk=0;
rst_n=0;
wave_choice=0;
step;step;
rst_n=1;
#1;check;
wave_choice=0; repeat(45) step; wave_choice=1; repeat(48) step; wave_choice=2; repeat(95) step; wave_choice=0; repeat(43) step;
repeat(400) begin
wave_choice=$urandom_range(0,2);
step;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
