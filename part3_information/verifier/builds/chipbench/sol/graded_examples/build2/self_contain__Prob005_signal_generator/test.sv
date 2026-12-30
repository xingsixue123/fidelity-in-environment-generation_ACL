`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg clk=0;
reg rst_n=0;
reg [1:0] wave_choice=0;
wire [4:0] wave_ref, wave_dut;
initial forever #5 clk=~clk;
RefModule good(.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));
task check; begin
samples=samples+1;
for(integer bitidx=0; bitidx<5; bitidx=bitidx+1) if (wave_ref[bitidx] !== 1'bx && wave_dut[bitidx] !== wave_ref[bitidx]) errors=errors+1;
end endtask
always @(posedge clk) begin #1; check(); end
always @(negedge clk) begin #1; check(); end
initial begin
rst_n=0;
repeat(3) @(negedge clk);
rst_n=1;
for(step=0;step<330;step=step+1) begin
@(negedge clk);
wave_choice=(step/33)%4;
if (step==310) begin rst_n=0; end else if(step==312) begin rst_n=1; end
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
