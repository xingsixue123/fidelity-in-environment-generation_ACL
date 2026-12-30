`timescale 1ns/1ps
module tb;
reg  clk_in;
reg  rst;
wire  clk_out_ref, clk_out_dut;
initial begin clk_in=0; forever #5 clk_in=~clk_in; end
RefModule ref_i(.clk_in(clk_in),.rst(rst),.clk_out(clk_out_ref));
TopModule dut_i(.clk_in(clk_in),.rst(rst),.clk_out(clk_out_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (clk_out_dut !== clk_out_ref) begin errors=errors+1; if (errors<8) $display("Mismatch clk_out at %0t: ref=%h dut=%h",$time,clk_out_ref,clk_out_dut); end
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
for(k=0;k<450;k=k+1) begin
@(negedge clk_in);
#1; check();
if (k==225) begin rst=0; #1; check(); end
if (k==226) begin rst=1; end
@(posedge clk_in); #1; check();
end $finish; end
endmodule
