`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg clk=0;
reg rst=0;
reg data=0;
wire flag_ref, flag_dut;
initial forever #5 clk=~clk;
RefModule good(.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
TopModule dut(.clk(clk), .rst(rst), .data(data), .flag(flag_dut));
task check; begin
samples=samples+1;
if (flag_ref !== 1'bx && flag_dut !== flag_ref) errors=errors+1;
end endtask
always @(posedge clk) begin #1; check(); end
always @(negedge clk) begin #1; check(); end
initial begin
rst=0;
repeat(3) @(negedge clk);
rst=1;
for(step=0;step<360;step=step+1) begin
@(negedge clk);
data = $urandom;
if (step==180) begin rst=0; end else if(step==182) begin rst=1; end
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
