`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
reg clk;
reg rst_n;
reg [7:0] a;
reg [7:0] b;
reg [7:0] c;
wire [7:0] d_ref, d_dut;
initial clk=0;
always #5 clk=~clk;
RefModule u_ref (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
TopModule u_dut (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));
task check; begin
samples=samples+1;
if ((d_dut !== d_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
rst_n = 1'b1;
a=0;
b=0;
c=0;
#2;
rst_n = 1'b0;
repeat (4) @(negedge clk);
#1; check();
rst_n = 1'b1;
for(i=0;i<260;i=i+1) begin
@(negedge clk);
a=$urandom;
b=$urandom;
c=$urandom;
#1; check();
@(posedge clk);
#2; check();
if (i==130) begin
rst_n = 1'b0;
#1; check();
@(posedge clk); #2; check();
rst_n = 1'b1;
end
end
#10; $finish;
end
endmodule
module slave_mod(input clk,rst_n,input [7:0] a,b, output reg [8:0] c_out); always @(posedge clk or negedge rst_n) if(!rst_n) c_out<=0; else c_out <= (a<b?a:b); endmodule
