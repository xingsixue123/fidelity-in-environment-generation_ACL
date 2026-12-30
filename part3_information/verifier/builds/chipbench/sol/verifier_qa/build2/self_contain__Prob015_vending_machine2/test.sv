`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg clk;
reg rst;
reg d1;
reg d2;
reg sel;
wire out1_ref, out1_dut;
wire out2_ref, out2_dut;
wire out3_ref, out3_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_ref),.out2(out2_ref),.out3(out3_ref));
TopModule dut(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_dut),.out2(out2_dut),.out3(out3_dut));
task check; begin samples=samples+1;
if (out1_ref!==1'bx && out1_ref !== out1_dut) errors=errors+1;
if (out2_ref!==1'bx && out2_ref !== out2_dut) errors=errors+1;
if (out3_ref!==1'bx && out3_ref !== out3_dut) errors=errors+1;
end endtask
initial begin
rst=0;
d1=0;
d2=0;
sel=0;
#1; check; repeat(3) @(negedge clk);
rst=1;
for(i=0;i<500;i=i+1) begin
@(negedge clk);
d1=($urandom % 2);
d2=($urandom % 2);
sel=($urandom % 2);
#1; check; @(posedge clk); #1; check;
if(i==250) begin
rst=0;
#1;check;
rst=1;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
