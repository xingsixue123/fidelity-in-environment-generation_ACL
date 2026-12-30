`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg clk=0;
reg rst_n=0;
reg a=0;
wire match_ref, match_dut;
initial forever #5 clk=~clk;
RefModule good(.clk(clk), .rst_n(rst_n), .a(a), .match(match_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .a(a), .match(match_dut));
task check; begin
samples=samples+1;
if (match_ref !== 1'bx && match_dut !== match_ref) errors=errors+1;
end endtask
always @(posedge clk) begin #1; check(); end
always @(negedge clk) begin #1; check(); end
initial begin
rst_n=0;
repeat(3) @(negedge clk);
rst_n=1;
for(step=0;step<300;step=step+1) begin
@(negedge clk);
a = ((step/9)%3==0 ? (9'b011000110 >> (8-(step%9))) : (step/9)%3==1 ? (9'b111000110 >> (8-(step%9))) : (9'b011111110 >> (8-(step%9)))) & 1;
if (step==150) begin rst_n=0; end else if(step==152) begin rst_n=1; end
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
