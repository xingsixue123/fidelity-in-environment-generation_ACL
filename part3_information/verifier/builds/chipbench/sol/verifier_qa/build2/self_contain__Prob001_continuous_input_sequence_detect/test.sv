`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg clk;
reg rst_n;
reg a;
wire match_ref, match_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.a(a),.match(match_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.a(a),.match(match_dut));
task check; begin samples=samples+1;
if (match_ref!==1'bx && match_ref !== match_dut) errors=errors+1;
end endtask
initial begin
rst_n=0;
a=0;
#1; check; repeat(3) @(negedge clk);
rst_n=1;
for(i=0;i<800;i=i+1) begin
@(negedge clk);
a=(i>=20 && i<28)?((8'b01110001>>(27-i))&1'b1):($urandom%2);
#1; check; @(posedge clk); #1; check;
if(i==400) begin
rst_n=0;
#1;check;
rst_n=1;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
