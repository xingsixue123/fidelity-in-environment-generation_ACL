`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
reg clk;
reg rst_n;
reg set;
reg [3:0] set_num;
wire zero_ref, zero_dut;
wire [3:0] number_ref, number_dut;
initial clk=0;
always #5 clk=~clk;
RefModule u_ref (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_ref), .number(number_ref));
TopModule u_dut (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_dut), .number(number_dut));
task check; begin
samples=samples+1;
if ((zero_dut !== zero_ref) || (number_dut !== number_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
rst_n = 1'b1;
set=0;
set_num=0;
#2;
rst_n = 1'b0;
repeat (4) @(negedge clk);
#1; check();
rst_n = 1'b1;
for(i=0;i<260;i=i+1) begin
@(negedge clk);
set=(i%19==0);
set_num=i%10;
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
