`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg clk_in=0;
reg rst=0;
wire clk_out_ref, clk_out_dut;
initial forever #5 clk_in=~clk_in;
RefModule good(.clk_in(clk_in), .rst(rst), .clk_out(clk_out_ref));
TopModule dut(.clk_in(clk_in), .rst(rst), .clk_out(clk_out_dut));
task check; begin
samples=samples+1;
if (clk_out_ref !== 1'bx && clk_out_dut !== clk_out_ref) errors=errors+1;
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
