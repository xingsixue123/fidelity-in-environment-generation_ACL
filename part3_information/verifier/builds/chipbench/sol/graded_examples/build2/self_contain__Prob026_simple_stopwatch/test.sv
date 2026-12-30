`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg clk=0;
reg rst_n=0;
wire [5:0] second_ref, second_dut;
wire [5:0] minute_ref, minute_dut;
initial forever #5 clk=~clk;
RefModule good(.clk(clk), .rst_n(rst_n), .second(second_ref), .minute(minute_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .second(second_dut), .minute(minute_dut));
task check; begin
samples=samples+1;
for(integer bitidx=0; bitidx<6; bitidx=bitidx+1) if (second_ref[bitidx] !== 1'bx && second_dut[bitidx] !== second_ref[bitidx]) errors=errors+1;
for(integer bitidx=0; bitidx<6; bitidx=bitidx+1) if (minute_ref[bitidx] !== 1'bx && minute_dut[bitidx] !== minute_ref[bitidx]) errors=errors+1;
end endtask
always @(posedge clk) begin #1; check(); end
always @(negedge clk) begin #1; check(); end
initial begin
rst_n=0;
repeat(3) @(negedge clk);
rst_n=1;
for(step=0;step<3800;step=step+1) begin
@(negedge clk);

if (step==1900) begin rst_n=0; end else if(step==1902) begin rst_n=1; end
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
