`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk_fast=0;
reg clk_slow=0;
reg rst_n=0;
reg data_in=0;
wire data_out_r,data_out_d;
RefModule ref_inst(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(data_out_r));
TopModule dut_inst(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(data_out_d));
always #5 clk_fast=~clk_fast;
always #50 clk_slow=~clk_slow;
task check; begin samples=samples+1; if((data_out_r !== data_out_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "self_contain__Prob025_pulse_synchronization_circuit",$time);end end endtask
initial rst_n=0;
integer k; initial begin
#2; check; #18;
rst_n=1;
data_in=0;
for(k=0;k<550;k=k+1) begin @(negedge clk_fast); #1;
data_in=(k%50==5);
if(k%137==136) rst_n=0; else rst_n=1;
#2; check; @(posedge clk_fast); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
