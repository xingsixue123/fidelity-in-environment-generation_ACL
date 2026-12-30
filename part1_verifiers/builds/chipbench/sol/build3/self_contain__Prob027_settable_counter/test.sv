`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk=0;
reg rst_n=0;
reg set=0;
reg [3:0] set_num=0;
wire zero_r,zero_d;
wire [3:0] number_r,number_d;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(zero_r),.number(number_r));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(zero_d),.number(number_d));
always #5 clk=~clk;
task check; begin samples=samples+1; if((zero_r !== zero_d) || (number_r !== number_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "self_contain__Prob027_settable_counter",$time);end end endtask
initial rst_n=0;
integer k; initial begin
#2; check; #18;
rst_n=1;
set=0;
set_num=0;
for(k=0;k<350;k=k+1) begin @(negedge clk); #1;
set=$random;
set_num=$random;
if(k%137==136) rst_n=0; else rst_n=1;
#2; check; @(posedge clk); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
