`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg clk=0;
reg rst_n=0;
reg pass_request=0;
wire [7:0] clock_ref, clock_dut;
wire red_ref, red_dut;
wire yellow_ref, yellow_dut;
wire green_ref, green_dut;
initial forever #5 clk=~clk;
RefModule good(.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_ref), .red(red_ref), .yellow(yellow_ref), .green(green_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_dut), .red(red_dut), .yellow(yellow_dut), .green(green_dut));
task check; begin
samples=samples+1;
for(integer bitidx=0; bitidx<8; bitidx=bitidx+1) if (clock_ref[bitidx] !== 1'bx && clock_dut[bitidx] !== clock_ref[bitidx]) errors=errors+1;
if (red_ref !== 1'bx && red_dut !== red_ref) errors=errors+1;
if (yellow_ref !== 1'bx && yellow_dut !== yellow_ref) errors=errors+1;
if (green_ref !== 1'bx && green_dut !== green_ref) errors=errors+1;
end endtask
always @(posedge clk) begin #1; check(); end
always @(negedge clk) begin #1; check(); end
initial begin
rst_n=0;
repeat(3) @(negedge clk);
rst_n=1;
for(step=0;step<300;step=step+1) begin
@(negedge clk);
pass_request=(step%97>=38 && step%97<42);
if (step==150) begin rst_n=0; end else if(step==152) begin rst_n=1; end
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
