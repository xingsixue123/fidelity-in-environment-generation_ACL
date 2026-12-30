`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk=0;
reg rst_n=0;
reg [3:0] mul_a=0;
reg [3:0] mul_b=0;
wire [7:0] mul_out_r,mul_out_d;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.mul_a(mul_a),.mul_b(mul_b),.mul_out(mul_out_r));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.mul_a(mul_a),.mul_b(mul_b),.mul_out(mul_out_d));
always #5 clk=~clk;
task check; begin samples=samples+1; if((mul_out_r !== mul_out_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "self_contain__Prob032_pipeline_multiplier",$time);end end endtask
initial rst_n=0;
integer k; initial begin
#2; check; #18;
rst_n=1;
mul_a=0;
mul_b=0;
for(k=0;k<300;k=k+1) begin @(negedge clk); #1;
mul_a=$random;
mul_b=$random;
if(k%137==136) rst_n=0; else rst_n=1;
#2; check; @(posedge clk); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
