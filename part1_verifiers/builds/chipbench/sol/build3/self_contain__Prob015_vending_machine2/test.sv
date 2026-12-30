`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk=0;
reg rst=0;
reg d1=0;
reg d2=0;
reg sel=0;
wire out1_r,out1_d;
wire out2_r,out2_d;
wire out3_r,out3_d;
RefModule ref_inst(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_r),.out2(out2_r),.out3(out3_r));
TopModule dut_inst(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_d),.out2(out2_d),.out3(out3_d));
always #5 clk=~clk;
task check; begin samples=samples+1; if((out1_r !== out1_d) || (out2_r !== out2_d) || (out3_r !== out3_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "self_contain__Prob015_vending_machine2",$time);end end endtask
initial rst=0;
integer k; initial begin
#2; check; #18;
rst=1;
d1=0;
d2=0;
sel=0;
for(k=0;k<450;k=k+1) begin @(negedge clk); #1;
d1=$random;
d2=$random;
sel=$random;
if(k%137==136) rst=0; else rst=1;
#2; check; @(posedge clk); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
