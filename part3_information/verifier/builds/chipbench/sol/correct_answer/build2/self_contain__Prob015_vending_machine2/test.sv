`timescale 1ns/1ps
module tb;
reg  clk;
reg  rst;
reg  d1;
reg  d2;
reg  sel;
wire  out1_ref, out1_dut;
wire  out2_ref, out2_dut;
wire  out3_ref, out3_dut;
initial begin clk=0; forever #5 clk=~clk; end
RefModule ref_i(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_ref),.out2(out2_ref),.out3(out3_ref));
TopModule dut_i(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_dut),.out2(out2_dut),.out3(out3_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (out1_dut !== out1_ref) begin errors=errors+1; if (errors<8) $display("Mismatch out1 at %0t: ref=%h dut=%h",$time,out1_ref,out1_dut); end
if (out2_dut !== out2_ref) begin errors=errors+1; if (errors<8) $display("Mismatch out2 at %0t: ref=%h dut=%h",$time,out2_ref,out2_dut); end
if (out3_dut !== out3_ref) begin errors=errors+1; if (errors<8) $display("Mismatch out3 at %0t: ref=%h dut=%h",$time,out3_ref,out3_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
d1=0;
d2=0;
sel=0;
rst=1;
#1;
rst=0;
#1; check();
repeat(3) @(posedge clk); #1; check();
@(negedge clk);
rst=1;
for(k=0;k<600;k=k+1) begin
@(negedge clk);
d1=((k%7)==1);
d2=((k%7)==2);
sel=(k/11)%2;
#1; check();
if (k==300) begin rst=0; #1; check(); end
if (k==301) begin rst=1; end
@(posedge clk); #1; check();
end $finish; end
endmodule
