`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg clk;
reg rst_n;
reg data;
wire match_ref, match_dut;
wire not_match_ref, not_match_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.data(data),.match(match_ref),.not_match(not_match_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.data(data),.match(match_dut),.not_match(not_match_dut));
task check; begin samples=samples+1;
if (match_ref!==1'bx && match_ref !== match_dut) errors=errors+1;
if (not_match_ref!==1'bx && not_match_ref !== not_match_dut) errors=errors+1;
end endtask
initial begin
rst_n=0;
data=0;
#1; check; repeat(3) @(negedge clk);
rst_n=1;
for(i=0;i<500;i=i+1) begin
@(negedge clk);
data=(i<60 && i%6<6)?((6'b011100>>(5-i%6))&1'b1):($urandom%2);
#1; check; @(posedge clk); #1; check;
if(i==250) begin
rst_n=0;
#1;check;
rst_n=1;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
