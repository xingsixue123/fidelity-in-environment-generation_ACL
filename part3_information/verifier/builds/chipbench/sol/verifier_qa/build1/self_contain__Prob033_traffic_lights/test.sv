`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk;
reg rst_n;
reg pass_request;
wire [7:0] clock_ref, clock_dut;
wire red_ref, red_dut;
wire yellow_ref, yellow_dut;
wire green_ref, green_dut;
RefModule u_ref(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock_ref),.red(red_ref),.yellow(yellow_ref),.green(green_ref));
TopModule u_dut(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock_dut),.red(red_dut),.yellow(yellow_dut),.green(green_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) for(j=0;j<8;j=j+1) if(clock_ref[j] !== 1'bx && clock_ref[j] !== clock_dut[j]) bad=1;
if(1) if(red_ref !== 1'bx && red_ref !== red_dut) bad=1;
if(1) if(yellow_ref !== 1'bx && yellow_ref !== yellow_dut) bad=1;
if(1) if(green_ref !== 1'bx && green_ref !== green_dut) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task step; begin #4 clk=1;#1;check;#4 clk=0;#1;check;end endtask
initial begin
clk=0;
rst_n=0;
pass_request=0;
step;step;
rst_n=1;
#1;check;
pass_request=0;repeat(85) step;pass_request=1;repeat(20) step;pass_request=0;repeat(170) step;
repeat(400) begin
pass_request=$urandom;
step;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
