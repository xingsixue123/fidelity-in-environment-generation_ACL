`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk=0;
reg rst_n=0;
reg [7:0] data_in=0;
reg valid_a=0;
reg ready_b=0;
wire ready_a_r,ready_a_d;
wire valid_b_r,valid_b_d;
wire [9:0] data_out_r,data_out_d;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(ready_a_r),.valid_b(valid_b_r),.data_out(data_out_r));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(ready_a_d),.valid_b(valid_b_d),.data_out(data_out_d));
always #5 clk=~clk;
task check; begin samples=samples+1; if((ready_a_r !== ready_a_d) || (valid_b_r !== valid_b_d) || (data_out_r !== data_out_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "self_contain__Prob007_data_accumulation_output",$time);end end endtask
initial rst_n=0;
integer k; initial begin
#2; check; #18;
rst_n=1;
data_in=0;
valid_a=0;
ready_b=0;
for(k=0;k<500;k=k+1) begin @(negedge clk); #1;
data_in=$random;
valid_a=(k%7!=0);
ready_b=(k%50<35);
if(k%137==136) rst_n=0; else rst_n=1;
#2; check; @(posedge clk); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
