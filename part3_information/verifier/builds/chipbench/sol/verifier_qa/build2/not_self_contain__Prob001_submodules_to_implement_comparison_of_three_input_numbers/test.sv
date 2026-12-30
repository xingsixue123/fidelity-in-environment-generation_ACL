`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg clk;
reg rst_n;
reg [7:0] a;
reg [7:0] b;
reg [7:0] c;
wire [7:0] d_ref, d_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(d_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(d_dut));
task check; begin samples=samples+1;
for(j=0;j<8;j=j+1) if(d_ref[j]!==1'bx && d_ref[j]!==d_dut[j]) errors=errors+1;
end endtask
initial begin
rst_n=0;
a=0;
b=0;
c=0;
#1; check; repeat(3) @(negedge clk);
rst_n=1;
for(i=0;i<500;i=i+1) begin
@(negedge clk);
a=$urandom;
b=$urandom;
c=$urandom;
#1; check; @(posedge clk); #1; check;
if(i==250) begin
rst_n=0;
#1;check;
rst_n=1;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
