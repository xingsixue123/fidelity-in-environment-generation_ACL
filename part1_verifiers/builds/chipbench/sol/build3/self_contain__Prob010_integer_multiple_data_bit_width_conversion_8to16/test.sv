`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk=0;
reg rst_n=0;
reg valid_in=0;
reg [7:0] data_in=0;
wire valid_out_r,valid_out_d;
wire [15:0] data_out_r,data_out_d;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(valid_out_r),.data_out(data_out_r));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(valid_out_d),.data_out(data_out_d));
always #5 clk=~clk;
task check; begin samples=samples+1; if((valid_out_r !== valid_out_d) || (data_out_r !== data_out_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "self_contain__Prob010_integer_multiple_data_bit_width_conversion_8to16",$time);end end endtask
initial rst_n=0;
integer k; initial begin
#2; check; #18;
rst_n=1;
valid_in=0;
data_in=0;
for(k=0;k<450;k=k+1) begin @(negedge clk); #1;
valid_in=(k%7!=0);
data_in=$random;
if(k%137==136) rst_n=0; else rst_n=1;
#2; check; @(posedge clk); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
