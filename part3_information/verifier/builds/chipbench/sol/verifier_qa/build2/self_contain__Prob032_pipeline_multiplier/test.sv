`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg clk;
reg rst_n;
reg [3:0] mul_a;
reg [3:0] mul_b;
wire [7:0] mul_out_ref, mul_out_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.mul_a(mul_a),.mul_b(mul_b),.mul_out(mul_out_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.mul_a(mul_a),.mul_b(mul_b),.mul_out(mul_out_dut));
task check; begin samples=samples+1;
for(j=0;j<8;j=j+1) if(mul_out_ref[j]!==1'bx && mul_out_ref[j]!==mul_out_dut[j]) errors=errors+1;
end endtask
initial begin
rst_n=0;
mul_a=0;
mul_b=0;
#1; check; repeat(3) @(negedge clk);
rst_n=1;
for(i=0;i<500;i=i+1) begin
@(negedge clk);
mul_a=$urandom;
mul_b=$urandom;
#1; check; @(posedge clk); #1; check;
if(i==250) begin
rst_n=0;
#1;check;
rst_n=1;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
