`timescale 1ns/1ps
module tb;
reg  clk;
reg  rst_n;
reg  mode;
wire [3:0] number_ref, number_dut;
wire  zero_ref, zero_dut;
initial begin clk=0; forever #5 clk=~clk; end
RefModule ref_i(.clk(clk),.rst_n(rst_n),.mode(mode),.number(number_ref),.zero(zero_ref));
TopModule dut_i(.clk(clk),.rst_n(rst_n),.mode(mode),.number(number_dut),.zero(zero_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (number_dut !== number_ref) begin errors=errors+1; if (errors<8) $display("Mismatch number at %0t: ref=%h dut=%h",$time,number_ref,number_dut); end
if (zero_dut !== zero_ref) begin errors=errors+1; if (errors<8) $display("Mismatch zero at %0t: ref=%h dut=%h",$time,zero_ref,zero_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
mode=0;
rst_n=1;
#1;
rst_n=0;
#1; check();
repeat(3) @(posedge clk); #1; check();
@(negedge clk);
rst_n=1;
for(k=0;k<600;k=k+1) begin
@(negedge clk);
mode=(k/23)%2;
#1; check();
if (k==300) begin rst_n=0; #1; check(); end
if (k==301) begin rst_n=1; end
@(posedge clk); #1; check();
end $finish; end
endmodule
