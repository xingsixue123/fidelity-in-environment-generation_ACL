`timescale 1ns/1ps
module tb;
reg clk=0; always #5 clk=~clk;
reg rst_n=0;
reg valid_a=0;
reg data_a=0;
wire ready_a_r,ready_a_c;
wire valid_b_r,valid_b_c;
wire [5:0] data_b_r,data_b_c;
integer errors=0,samples=0;
RefModule r(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(ready_a_r),.valid_b(valid_b_r),.data_b(data_b_r));
TopModule dut(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(ready_a_c),.valid_b(valid_b_c),.data_b(data_b_c));
task check;begin samples=samples+1;if((ready_a_r !== ready_a_c) || (valid_b_r !== valid_b_c) || (data_b_r !== data_b_c)) errors=errors+1;end endtask
always @(posedge clk) begin #1; if(testing) check();end
always @(negedge clk) begin #1; if(testing) check();end
reg testing=0;integer i;
initial begin
repeat(3) @(negedge clk);
rst_n=1;
testing=1;
for(i=0;i<300;i=i+1) begin
@(negedge clk);
valid_a=$urandom;
data_a=$urandom;
if(i==150) begin rst_n=0;#1;check();#1;rst_n=1; end
end
repeat(3) @(negedge clk);
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
