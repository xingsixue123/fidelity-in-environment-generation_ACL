`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg clk=0;
reg rst_n=0;
reg valid_a=0;
reg data_a=0;
wire ready_a_ref, ready_a_dut;
wire valid_b_ref, valid_b_dut;
wire [5:0] data_b_ref, data_b_dut;
initial forever #5 clk=~clk;
RefModule good(.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a), .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_b(data_b_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a), .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_b(data_b_dut));
task check; begin
samples=samples+1;
if (ready_a_ref !== 1'bx && ready_a_dut !== ready_a_ref) errors=errors+1;
if (valid_b_ref !== 1'bx && valid_b_dut !== valid_b_ref) errors=errors+1;
for(integer bitidx=0; bitidx<6; bitidx=bitidx+1) if (data_b_ref[bitidx] !== 1'bx && data_b_dut[bitidx] !== data_b_ref[bitidx]) errors=errors+1;
end endtask
always @(posedge clk) begin #1; check(); end
always @(negedge clk) begin #1; check(); end
initial begin
rst_n=0;
repeat(3) @(negedge clk);
rst_n=1;
for(step=0;step<300;step=step+1) begin
@(negedge clk);
valid_a=(step%13<9); data_a=$urandom;
if (step==150) begin rst_n=0; end else if(step==152) begin rst_n=1; end
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
