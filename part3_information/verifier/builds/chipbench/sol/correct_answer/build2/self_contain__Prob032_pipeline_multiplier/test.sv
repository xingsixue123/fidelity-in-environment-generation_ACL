`timescale 1ns/1ps
module tb;
reg  clk;
reg  rst_n;
reg [3:0] mul_a;
reg [3:0] mul_b;
wire [7:0] mul_out_ref, mul_out_dut;
initial begin clk=0; forever #5 clk=~clk; end
RefModule ref_i(.clk(clk),.rst_n(rst_n),.mul_a(mul_a),.mul_b(mul_b),.mul_out(mul_out_ref));
TopModule dut_i(.clk(clk),.rst_n(rst_n),.mul_a(mul_a),.mul_b(mul_b),.mul_out(mul_out_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (mul_out_dut !== mul_out_ref) begin errors=errors+1; if (errors<8) $display("Mismatch mul_out at %0t: ref=%h dut=%h",$time,mul_out_ref,mul_out_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
mul_a=0;
mul_b=0;
rst_n=1;
#1;
rst_n=0;
#1; check();
repeat(3) @(posedge clk); #1; check();
@(negedge clk);
rst_n=1;
for(k=0;k<600;k=k+1) begin
@(negedge clk);
mul_a=$urandom;
mul_b=$urandom;
#1; check();
if (k==300) begin rst_n=0; #1; check(); end
if (k==301) begin rst_n=1; end
@(posedge clk); #1; check();
end $finish; end
endmodule
