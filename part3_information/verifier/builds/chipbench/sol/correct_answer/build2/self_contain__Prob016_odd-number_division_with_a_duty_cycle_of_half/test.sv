`timescale 1ns/1ps
module tb;
reg  clk_in;
reg  rst;
wire  clk_out7_ref, clk_out7_dut;
initial begin clk_in=0; forever #5 clk_in=~clk_in; end
RefModule ref_i(.clk_in(clk_in),.rst(rst),.clk_out7(clk_out7_ref));
TopModule dut_i(.clk_in(clk_in),.rst(rst),.clk_out7(clk_out7_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (clk_out7_dut !== clk_out7_ref) begin errors=errors+1; if (errors<8) $display("Mismatch clk_out7 at %0t: ref=%h dut=%h",$time,clk_out7_ref,clk_out7_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
rst=1;
#1;
rst=0;
#1; check();
repeat(3) @(posedge clk_in); #1; check();
@(negedge clk_in);
rst=1;
for(k=0;k<600;k=k+1) begin
@(negedge clk_in);
#1; check();
if (k==300) begin rst=0; #1; check(); end
if (k==301) begin rst=1; end
@(posedge clk_in); #1; check();
end $finish; end
endmodule
