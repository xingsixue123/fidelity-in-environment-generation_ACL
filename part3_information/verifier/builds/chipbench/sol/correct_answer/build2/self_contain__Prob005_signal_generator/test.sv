`timescale 1ns/1ps
module tb;
reg  clk;
reg  rst_n;
reg [1:0] wave_choice;
wire [4:0] wave_ref, wave_dut;
initial begin clk=0; forever #5 clk=~clk; end
RefModule ref_i(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave_ref));
TopModule dut_i(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (wave_dut !== wave_ref) begin errors=errors+1; if (errors<8) $display("Mismatch wave at %0t: ref=%h dut=%h",$time,wave_ref,wave_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
wave_choice=0;
rst_n=1;
#1;
rst_n=0;
#1; check();
repeat(3) @(posedge clk); #1; check();
@(negedge clk);
rst_n=1;
for(k=0;k<600;k=k+1) begin
@(negedge clk);
wave_choice=(k/45)%3;
#1; check();
if (k==300) begin rst_n=0; #1; check(); end
if (k==301) begin rst_n=1; end
@(posedge clk); #1; check();
end $finish; end
endmodule
