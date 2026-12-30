`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk=0;
reg rst_n=0;
reg [1:0] wave_choice=0;
wire [4:0] wave_r,wave_d;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave_r));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave_d));
always #5 clk=~clk;
task check; begin samples=samples+1; if((wave_r !== wave_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "self_contain__Prob005_signal_generator",$time);end end endtask
initial rst_n=0;
integer k; initial begin
#2; check; #18;
rst_n=1;
wave_choice=0;
for(k=0;k<350;k=k+1) begin @(negedge clk); #1;
wave_choice=(k<60?0:k<140?1:k<240?2:(k/20)%3);
if(k%137==136) rst_n=0; else rst_n=1;
#2; check; @(posedge clk); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
