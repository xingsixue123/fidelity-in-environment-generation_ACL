`timescale 1ns/1ps
module tb;
reg  clk;
reg  rst_n;
wire [3:0] gray_out_ref, gray_out_dut;
initial begin clk=0; forever #5 clk=~clk; end
RefModule ref_i(.clk(clk),.rst_n(rst_n),.gray_out(gray_out_ref));
TopModule dut_i(.clk(clk),.rst_n(rst_n),.gray_out(gray_out_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (gray_out_dut !== gray_out_ref) begin errors=errors+1; if (errors<8) $display("Mismatch gray_out at %0t: ref=%h dut=%h",$time,gray_out_ref,gray_out_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
rst_n=1;
#1;
rst_n=0;
#1; check();
repeat(3) @(posedge clk); #1; check();
@(negedge clk);
rst_n=1;
for(k=0;k<600;k=k+1) begin
@(negedge clk);
#1; check();
if (k==300) begin rst_n=0; #1; check(); end
if (k==301) begin rst_n=1; end
@(posedge clk); #1; check();
end $finish; end
endmodule
