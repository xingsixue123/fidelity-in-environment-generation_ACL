`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg clk;
reg rst_n;
reg [1:0] wave_choice;
wire [4:0] wave_ref, wave_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave_dut));
task check; begin samples=samples+1;
for(j=0;j<5;j=j+1) if(wave_ref[j]!==1'bx && wave_ref[j]!==wave_dut[j]) errors=errors+1;
end endtask
initial begin
rst_n=0;
wave_choice=0;
#1; check; repeat(3) @(negedge clk);
rst_n=1;
for(i=0;i<1000;i=i+1) begin
@(negedge clk);
wave_choice=i<900?(i/100)%3:($urandom%3);
#1; check; @(posedge clk); #1; check;
if(i==500) begin
rst_n=0;
#1;check;
rst_n=1;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
