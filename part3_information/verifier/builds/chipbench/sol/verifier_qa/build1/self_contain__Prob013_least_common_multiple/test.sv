`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk;
reg rst_n;
reg [7:0] A;
reg [7:0] B;
reg vld_in;
wire [15:0] lcm_out_ref, lcm_out_dut;
wire [7:0] mcd_out_ref, mcd_out_dut;
wire vld_out_ref, vld_out_dut;
RefModule u_ref(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_out_ref),.mcd_out(mcd_out_ref),.vld_out(vld_out_ref));
TopModule u_dut(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_out_dut),.mcd_out(mcd_out_dut),.vld_out(vld_out_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(vld_out_ref) for(j=0;j<16;j=j+1) if(lcm_out_ref[j] !== 1'bx && lcm_out_ref[j] !== lcm_out_dut[j]) bad=1;
if(vld_out_ref) for(j=0;j<8;j=j+1) if(mcd_out_ref[j] !== 1'bx && mcd_out_ref[j] !== mcd_out_dut[j]) bad=1;
if(1) if(vld_out_ref !== 1'bx && vld_out_ref !== vld_out_dut) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task step; begin #4 clk=1;#1;check;#4 clk=0;#1;check;end endtask
initial begin
clk=0;
rst_n=0;
A=0;
B=0;
vld_in=0;
step;step;
rst_n=1;
#1;check;
A=8'd6;B=8'd4;vld_in=1;step;vld_in=0;repeat(8) step;A=8'd255;B=1;vld_in=1;step;vld_in=0;repeat(20) step;A=0;B=8'd7;vld_in=1;step;vld_in=0;repeat(240) step;repeat(12) step;
repeat(400) begin
A=$urandom;
B=$urandom;
vld_in=0;
step;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
