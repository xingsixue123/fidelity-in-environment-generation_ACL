`timescale 1ns/1ps
module tb;
reg clk=0; always #5 clk=~clk;
reg rst_n=0;
reg [1:0] wave_choice=0;
wire [4:0] wave_r,wave_c;
integer errors=0,samples=0;
RefModule r(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave_r));
TopModule dut(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave_c));
task check;begin samples=samples+1;if((wave_r !== wave_c)) errors=errors+1;end endtask
always @(posedge clk) begin #1; if(testing) check();end
always @(negedge clk) begin #1; if(testing) check();end
reg testing=0;integer i;
initial begin
repeat(3) @(negedge clk);
rst_n=1;
testing=1;
for(i=0;i<700;i=i+1) begin
@(negedge clk);
wave_choice=$urandom;
wave_choice=(i/90)%3;
if(i==350) begin rst_n=0;#1;check();#1;rst_n=1; end
end
repeat(3) @(negedge clk);
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
