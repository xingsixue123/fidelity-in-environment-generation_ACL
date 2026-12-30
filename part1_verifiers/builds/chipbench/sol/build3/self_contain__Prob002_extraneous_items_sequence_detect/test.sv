`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk=0;
reg rst_n=0;
reg a=0;
wire match_r,match_d;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.a(a),.match(match_r));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.a(a),.match(match_d));
always #5 clk=~clk;
task check; begin samples=samples+1; if((match_r !== match_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "self_contain__Prob002_extraneous_items_sequence_detect",$time);end end endtask
initial rst_n=0;
integer k; initial begin
#2; check; #18;
rst_n=1;
a=0;
for(k=0;k<500;k=k+1) begin @(negedge clk); #1;
a=(k<120 ? ((9'b011000110 >> (9-1-(k%9))) & 1) : ($random & 1));
if(k%137==136) rst_n=0; else rst_n=1;
#2; check; @(posedge clk); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
