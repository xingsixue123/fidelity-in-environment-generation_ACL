`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg rst=0;
reg clk_in=0;
wire clk_out7_ref, clk_out7_dut;
initial forever #5 clk_in=~clk_in;
RefModule good(.rst(rst), .clk_in(clk_in), .clk_out7(clk_out7_ref));
TopModule dut(.rst(rst), .clk_in(clk_in), .clk_out7(clk_out7_dut));
task check; begin
samples=samples+1;
if (clk_out7_ref !== 1'bx && clk_out7_dut !== clk_out7_ref) errors=errors+1;
end endtask
always @(posedge clk_in) begin #1; check(); end
always @(negedge clk_in) begin #1; check(); end
initial begin
rst=0;
repeat(3) @(negedge clk_in);
rst=1;
for(step=0;step<360;step=step+1) begin
@(negedge clk_in);

if (step==180) begin rst=0; end else if(step==182) begin rst=1; end
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
