`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg clk=0;
reg rst_n=0;
reg set=0;
reg [3:0] set_num=0;
wire [3:0] number_ref, number_dut;
wire zero_ref, zero_dut;
initial forever #5 clk=~clk;
RefModule good(.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .number(number_ref), .zero(zero_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .number(number_dut), .zero(zero_dut));
task check; begin
samples=samples+1;
for(integer bitidx=0; bitidx<4; bitidx=bitidx+1) if (number_ref[bitidx] !== 1'bx && number_dut[bitidx] !== number_ref[bitidx]) errors=errors+1;
if (zero_ref !== 1'bx && zero_dut !== zero_ref) errors=errors+1;
end endtask
always @(posedge clk) begin #1; check(); end
always @(negedge clk) begin #1; check(); end
initial begin
rst_n=0;
repeat(3) @(negedge clk);
rst_n=1;
for(step=0;step<170;step=step+1) begin
@(negedge clk);
set=(step%19==0); set_num=step[3:0];
if (step==85) begin rst_n=0; end else if(step==87) begin rst_n=1; end
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
