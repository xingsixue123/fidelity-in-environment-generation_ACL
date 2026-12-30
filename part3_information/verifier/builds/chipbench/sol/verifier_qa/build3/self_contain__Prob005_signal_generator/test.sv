`timescale 1ns/1ps
module tb;
logic clk;
logic rst_n;
logic [1:0] wave_choice;
logic [4:0] wave_ref;
logic [4:0] wave_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; for(int k=0;k<5;k=k+1) if(wave_ref[k] !== 1'bx && wave_ref[k] !== wave_dut[k]) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst_n=0;
wave_choice=0;
for(integer i=0;i<250;i=i+1) begin
  @(negedge clk);
  wave_choice=$urandom;
  rst_n=(i<2 || (i>=125 && i<127)) ? 0 : 1;
  
if(i<51) wave_choice=0; else if(i<81) wave_choice=1; else if(i<131) wave_choice=2; else if(wave_choice==3) wave_choice=0;
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
