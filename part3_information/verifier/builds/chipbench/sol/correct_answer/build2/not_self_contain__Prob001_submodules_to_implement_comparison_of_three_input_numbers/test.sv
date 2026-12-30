`timescale 1ns/1ps
module tb;
reg  clk;
reg  rst_n;
reg [7:0] a;
reg [7:0] b;
reg [7:0] c;
wire [7:0] d_ref, d_dut;
initial begin clk=0; forever #5 clk=~clk; end
RefModule ref_i(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(d_ref));
TopModule dut_i(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(d_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (d_dut !== d_ref) begin errors=errors+1; if (errors<8) $display("Mismatch d at %0t: ref=%h dut=%h",$time,d_ref,d_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
a=0;
b=0;
c=0;
rst_n=1;
#1;
rst_n=0;
#1; check();
repeat(3) @(posedge clk); #1; check();
@(negedge clk);
rst_n=1;
for(k=0;k<600;k=k+1) begin
@(negedge clk);
a=$urandom;
b=$urandom;
c=$urandom;
#1; check();
if (k==300) begin rst_n=0; #1; check(); end
if (k==301) begin rst_n=1; end
@(posedge clk); #1; check();
end $finish; end
endmodule
