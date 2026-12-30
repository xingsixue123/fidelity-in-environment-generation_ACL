`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg clk=0;
reg rst_n=0;
reg [3:0] mul_a=0;
reg [3:0] mul_b=0;
wire [7:0] mul_out_ref, mul_out_dut;
initial forever #5 clk=~clk;
RefModule good(.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_dut));
task check; begin
samples=samples+1;
for(integer bitidx=0; bitidx<8; bitidx=bitidx+1) if (mul_out_ref[bitidx] !== 1'bx && mul_out_dut[bitidx] !== mul_out_ref[bitidx]) errors=errors+1;
end endtask
always @(posedge clk) begin #1; check(); end
always @(negedge clk) begin #1; check(); end
initial begin
rst_n=0;
repeat(3) @(negedge clk);
rst_n=1;
for(step=0;step<300;step=step+1) begin
@(negedge clk);
mul_a=step[3:0]; mul_b=step[7:4];
if (step==150) begin rst_n=0; end else if(step==152) begin rst_n=1; end
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
