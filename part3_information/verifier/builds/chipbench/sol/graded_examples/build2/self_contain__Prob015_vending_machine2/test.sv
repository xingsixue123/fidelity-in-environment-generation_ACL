`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg clk=0;
reg rst=0;
reg d1=0;
reg d2=0;
reg sel=0;
wire out1_ref, out1_dut;
wire out2_ref, out2_dut;
wire out3_ref, out3_dut;
initial forever #5 clk=~clk;
RefModule good(.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_ref), .out2(out2_ref), .out3(out3_ref));
TopModule dut(.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_dut), .out2(out2_dut), .out3(out3_dut));
task check; begin
samples=samples+1;
if (out1_ref !== 1'bx && out1_dut !== out1_ref) errors=errors+1;
if (out2_ref !== 1'bx && out2_dut !== out2_ref) errors=errors+1;
if (out3_ref !== 1'bx && out3_dut !== out3_ref) errors=errors+1;
end endtask
always @(posedge clk) begin #1; check(); end
always @(negedge clk) begin #1; check(); end
initial begin
rst=0;
repeat(3) @(negedge clk);
rst=1;
for(step=0;step<300;step=step+1) begin
@(negedge clk);
d1=(step%13<6); d2=(step%13>=6 && step%13<10); sel=(step/27)%2;
if (step==150) begin rst=0; end else if(step==152) begin rst=1; end
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
