`timescale 1ns/1ps
module tb;
reg clk=0; always #5 clk=~clk;
reg rst_n=0;
reg [7:0] A=0;
reg [7:0] B=0;
reg vld_in=0;
wire [15:0] lcm_out_r,lcm_out_c;
wire [7:0] mcd_out_r,mcd_out_c;
wire vld_out_r,vld_out_c;
integer errors=0,samples=0;
RefModule r(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_out_r),.mcd_out(mcd_out_r),.vld_out(vld_out_r));
TopModule dut(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_out_c),.mcd_out(mcd_out_c),.vld_out(vld_out_c));
task check;begin samples=samples+1;if((lcm_out_r !== lcm_out_c) || (mcd_out_r !== mcd_out_c) || (vld_out_r !== vld_out_c)) errors=errors+1;end endtask
always @(posedge clk) begin #1; if(testing) check();end
always @(negedge clk) begin #1; if(testing) check();end
reg testing=0;integer i;
initial begin
repeat(3) @(negedge clk);
rst_n=1;
testing=1;
for(i=0;i<700;i=i+1) begin
@(negedge clk);
A=$urandom;
B=$urandom;
vld_in=$urandom;
if(i%100==0) begin A=8'd48;B=8'd18;vld_in=1;end else if(i%100==1) vld_in=0;
end
repeat(3) @(negedge clk);
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
