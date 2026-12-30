`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
reg clk;
reg rst_n;
reg mode;
wire [3:0] number_ref, number_dut;
wire zero_ref, zero_dut;
initial clk=0;
always #5 clk=~clk;
RefModule u_ref (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_ref), .zero(zero_ref));
TopModule u_dut (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_dut), .zero(zero_dut));
task check; begin
samples=samples+1;
if ((number_dut !== number_ref) || (zero_dut !== zero_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
rst_n = 1'b1;
mode=0;
#2;
rst_n = 1'b0;
repeat (4) @(negedge clk);
#1; check();
rst_n = 1'b1;
for(i=0;i<260;i=i+1) begin
@(negedge clk);
mode=(i%13==0 || i%17==0 || ($urandom%4==0));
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
