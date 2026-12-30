`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk=0;
reg rst_n=0;
reg valid_a=0;
reg data_a=0;
wire ready_a_r,ready_a_d;
wire valid_b_r,valid_b_d;
wire [5:0] data_b_r,data_b_d;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(ready_a_r),.valid_b(valid_b_r),.data_b(data_b_r));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(ready_a_d),.valid_b(valid_b_d),.data_b(data_b_d));
always #5 clk=~clk;
task check; begin samples=samples+1; if((ready_a_r !== ready_a_d) || (valid_b_r !== valid_b_d) || (data_b_r !== data_b_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "self_contain__Prob006_data_serial-to-parallel_circuit",$time);end end endtask
initial rst_n=0;
integer k; initial begin
#2; check; #18;
rst_n=1;
valid_a=0;
data_a=0;
for(k=0;k<450;k=k+1) begin @(negedge clk); #1;
valid_a=(k%7!=0);
data_a=$random;
if(k%137==136) rst_n=0; else rst_n=1;
#2; check; @(posedge clk); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
