`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk=0;
reg rst_n=0;
reg data=0;
wire match_r,match_d;
wire not_match_r,not_match_d;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.data(data),.match(match_r),.not_match(not_match_r));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.data(data),.match(match_d),.not_match(not_match_d));
always #5 clk=~clk;
task check; begin samples=samples+1; if((match_r !== match_d) || (not_match_r !== not_match_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "self_contain__Prob003_non-overlapping_sequence_detect",$time);end end endtask
initial rst_n=0;
integer k; initial begin
#2; check; #18;
rst_n=1;
data=0;
for(k=0;k<500;k=k+1) begin @(negedge clk); #1;
data=(k<120 ? ((6'b011100 >> (6-1-(k%6))) & 1) : ($random & 1));
if(k%137==136) rst_n=0; else rst_n=1;
#2; check; @(posedge clk); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
