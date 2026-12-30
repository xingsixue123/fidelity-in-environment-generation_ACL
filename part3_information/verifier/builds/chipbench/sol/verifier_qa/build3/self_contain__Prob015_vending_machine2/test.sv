`timescale 1ns/1ps
module tb;
logic clk;
logic rst;
logic d1;
logic d2;
logic sel;
logic out1_ref;
logic out2_ref;
logic out3_ref;
logic out1_dut;
logic out2_dut;
logic out3_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_ref),.out2(out2_ref),.out3(out3_ref));
TopModule dut(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_dut),.out2(out2_dut),.out3(out3_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; if(out1_ref !== 1'bx && out1_ref !== out1_dut) bad=1;
if(out2_ref !== 1'bx && out2_ref !== out2_dut) bad=1;
if(out3_ref !== 1'bx && out3_ref !== out3_dut) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst=0;
d1=0; d2=0; sel=0;
for(integer i=0;i<400;i=i+1) begin
  @(negedge clk);
  d1=$urandom;
d2=$urandom;
sel=$urandom;
  rst=(i<2 || (i>=200 && i<202)) ? 0 : 1;
  
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
