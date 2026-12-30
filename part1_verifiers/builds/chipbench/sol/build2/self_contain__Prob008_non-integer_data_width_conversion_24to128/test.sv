`timescale 1ns/1ps
module tb;
reg clk=0; always #5 clk=~clk;
reg rst_n=0;
reg valid_in=0;
reg [23:0] data_in=0;
wire valid_out_r,valid_out_c;
wire [127:0] data_out_r,data_out_c;
integer errors=0,samples=0;
RefModule r(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(valid_out_r),.data_out(data_out_r));
TopModule dut(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(valid_out_c),.data_out(data_out_c));
task check;begin samples=samples+1;if((valid_out_r !== valid_out_c) || (data_out_r !== data_out_c)) errors=errors+1;end endtask
always @(posedge clk) begin #1; if(testing) check();end
always @(negedge clk) begin #1; if(testing) check();end
reg testing=0;integer i;
initial begin
repeat(3) @(negedge clk);
rst_n=1;
testing=1;
for(i=0;i<500;i=i+1) begin
@(negedge clk);
valid_in=$urandom;
data_in=$urandom;
if(i==250) begin rst_n=0;#1;check();#1;rst_n=1; end
end
repeat(3) @(negedge clk);
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
