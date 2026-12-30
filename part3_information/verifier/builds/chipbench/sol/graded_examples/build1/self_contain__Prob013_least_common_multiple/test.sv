`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
reg clk;
reg rst_n;
reg [7:0] A;
reg [7:0] B;
reg vld_in;
wire [15:0] lcm_out_ref, lcm_out_dut;
wire [7:0] mcd_out_ref, mcd_out_dut;
wire vld_out_ref, vld_out_dut;
initial clk=0;
always #5 clk=~clk;
RefModule u_ref (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_ref), .mcd_out(mcd_out_ref), .vld_out(vld_out_ref));
TopModule u_dut (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_dut), .mcd_out(mcd_out_dut), .vld_out(vld_out_dut));
task check; begin
samples=samples+1;
if ((lcm_out_dut !== lcm_out_ref) || (mcd_out_dut !== mcd_out_ref) || (vld_out_dut !== vld_out_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
rst_n = 1'b1;
A=0;
B=0;
vld_in=0;
#2;
rst_n = 1'b0;
repeat (4) @(negedge clk);
#1; check();
rst_n = 1'b1;
for(i=0;i<260;i=i+1) begin
@(negedge clk);
A=(i==0 || i==3)?0:(i==6 || i==9)?8'd6:$urandom;
B=(i==0 || i==6)?0:(i==3)?8'd7:(i==9)?8'd8:$urandom;
vld_in=(i<10)?(i==0 || i==3 || i==6 || i==9):(i%13==0 || i%17==0 || ($urandom%4==0));
#1; check();
@(posedge clk);
#2; check();
if (i==130) begin
rst_n = 1'b0;
#1; check();
@(posedge clk); #2; check();
rst_n = 1'b1;
end
end
#10; $finish;
end
endmodule
