`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk=0;
reg rst_n=0;
reg [7:0] A=0;
reg [7:0] B=0;
reg vld_in=0;
wire [15:0] lcm_out_r,lcm_out_d;
wire [7:0] mcd_out_r,mcd_out_d;
wire vld_out_r,vld_out_d;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_out_r),.mcd_out(mcd_out_r),.vld_out(vld_out_r));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_out_d),.mcd_out(mcd_out_d),.vld_out(vld_out_d));
always #5 clk=~clk;
task check; begin samples=samples+1; if((lcm_out_r !== lcm_out_d) || (mcd_out_r !== mcd_out_d) || (vld_out_r !== vld_out_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "self_contain__Prob013_least_common_multiple",$time);end end endtask
initial rst_n=0;
integer k; initial begin
#2; check; #18;
rst_n=1;
A=0;
B=0;
vld_in=0;
for(k=0;k<700;k=k+1) begin @(negedge clk); #1;
A=(k<10?0:$random);
B=(k<10?8:$random);
vld_in=$random;
if(k%137==136) rst_n=0; else rst_n=1;
#2; check; @(posedge clk); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
