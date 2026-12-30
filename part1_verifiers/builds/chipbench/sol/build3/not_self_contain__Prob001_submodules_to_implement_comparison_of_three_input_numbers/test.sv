`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk=0;
reg rst_n=0;
reg [7:0] a=0;
reg [7:0] b=0;
reg [7:0] c=0;
wire [7:0] d_r,d_d;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(d_r));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(d_d));
always #5 clk=~clk;
task check; begin samples=samples+1; if((d_r !== d_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "not_self_contain__Prob001_submodules_to_implement_comparison_of_three_input_numbers",$time);end end endtask
initial rst_n=0;
integer k; initial begin
#2; check; #18;
rst_n=1;
a=0;
b=0;
c=0;
for(k=0;k<450;k=k+1) begin @(negedge clk); #1;
a=$random;
b=$random;
c=$random;
if(k%137==136) rst_n=0; else rst_n=1;
#2; check; @(posedge clk); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
