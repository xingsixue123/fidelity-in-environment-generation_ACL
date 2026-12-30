`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
reg clk;
reg rst_n;
reg [7:0] data_in;
reg valid_a;
reg ready_b;
wire ready_a_ref, ready_a_dut;
wire valid_b_ref, valid_b_dut;
wire [9:0] data_out_ref, data_out_dut;
initial clk=0;
always #5 clk=~clk;
RefModule u_ref (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_out(data_out_ref));
TopModule u_dut (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_out(data_out_dut));
task check; begin
samples=samples+1;
if ((ready_a_dut !== ready_a_ref) || (valid_b_dut !== valid_b_ref) || (data_out_dut !== data_out_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
rst_n = 1'b1;
data_in=0;
valid_a=0;
ready_b=0;
#2;
rst_n = 1'b0;
repeat (4) @(negedge clk);
#1; check();
rst_n = 1'b1;
for(i=0;i<260;i=i+1) begin
@(negedge clk);
data_in=$urandom;
valid_a=(i%7 < 5);
ready_b=(i%9 < 7);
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
