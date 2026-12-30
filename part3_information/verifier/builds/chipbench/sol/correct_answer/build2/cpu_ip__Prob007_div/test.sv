`timescale 1ns/1ps
module tb;
reg  clk;
reg  rst;
reg  signed_div_i;
reg [31:0] opdata1_i;
reg [31:0] opdata2_i;
reg  start_i;
reg  annul_i;
wire [63:0] result_o_ref, result_o_dut;
wire  ready_o_ref, ready_o_dut;
initial begin clk=0; forever #5 clk=~clk; end
RefModule ref_i(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(result_o_ref),.ready_o(ready_o_ref));
TopModule dut_i(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(result_o_dut),.ready_o(ready_o_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (result_o_dut !== result_o_ref) begin errors=errors+1; if (errors<8) $display("Mismatch result_o at %0t: ref=%h dut=%h",$time,result_o_ref,result_o_dut); end
if (ready_o_dut !== ready_o_ref) begin errors=errors+1; if (errors<8) $display("Mismatch ready_o at %0t: ref=%h dut=%h",$time,ready_o_ref,ready_o_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
signed_div_i=0;
opdata1_i=0;
opdata2_i=0;
start_i=0;
annul_i=0;
rst=0;
#1;
rst=1;
#1; check();
repeat(3) @(posedge clk); #1; check();
@(negedge clk);
rst=0;
for(k=0;k<500;k=k+1) begin
@(negedge clk);
signed_div_i=$urandom;
opdata1_i=(k%55<20)?32'd100:32'hffffff9c;
opdata2_i=(k%55==0)?0:((k%55<20)?32'd3:32'h80000001);
start_i=(k%55<44);
annul_i=(k%55==25);
#1; check();
if (k==250) begin rst=1; #1; check(); end
if (k==251) begin rst=0; end
@(posedge clk); #1; check();
end $finish; end
endmodule
