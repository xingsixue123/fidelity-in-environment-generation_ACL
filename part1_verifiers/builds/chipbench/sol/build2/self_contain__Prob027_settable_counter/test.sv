`timescale 1ns/1ps
module tb;
reg clk=0; always #5 clk=~clk;
reg rst_n=0;
reg set=0;
reg [3:0] set_num=0;
wire zero_r,zero_c;
wire [3:0] number_r,number_c;
integer errors=0,samples=0;
RefModule r(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(zero_r),.number(number_r));
TopModule dut(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(zero_c),.number(number_c));
task check;begin samples=samples+1;if((zero_r !== zero_c) || (number_r !== number_c)) errors=errors+1;end endtask
always @(posedge clk) begin #1; if(testing) check();end
always @(negedge clk) begin #1; if(testing) check();end
reg testing=0;integer i;
initial begin
repeat(3) @(negedge clk);
rst_n=1;
testing=1;
for(i=0;i<500;i=i+1) begin
@(negedge clk);
set=$urandom;
set_num=$urandom;
if(i==250) begin rst_n=0;#1;check();#1;rst_n=1; end
end
repeat(3) @(negedge clk);
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
