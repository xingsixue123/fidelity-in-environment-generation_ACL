`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg clk=0;
reg rst_n=0;
reg [7:0] a=0;
reg [7:0] b=0;
reg [7:0] c=0;
wire [7:0] d_ref, d_dut;
initial forever #5 clk=~clk;
RefModule good(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));
task check; begin
samples=samples+1;
for(integer bitidx=0; bitidx<8; bitidx=bitidx+1) if (d_ref[bitidx] !== 1'bx && d_dut[bitidx] !== d_ref[bitidx]) errors=errors+1;
end endtask
always @(posedge clk) begin #1; check(); end
always @(negedge clk) begin #1; check(); end
initial begin
rst_n=0;
repeat(3) @(negedge clk);
rst_n=1;
for(step=0;step<260;step=step+1) begin
@(negedge clk);
a=step[7:0]; b=~step[7:0]; c=(step*17)&255;
if (step==130) begin rst_n=0; end else if(step==132) begin rst_n=1; end
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
module slave_mod(input clk, rst_n, input [7:0] a,b, output reg [7:0] c_out);
 always @(posedge clk or negedge rst_n) if (!rst_n) c_out<=0; else c_out <= a<b ? a : b;
endmodule
