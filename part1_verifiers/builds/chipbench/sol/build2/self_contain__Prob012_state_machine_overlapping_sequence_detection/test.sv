`timescale 1ns/1ps
module tb;
reg clk=0; always #5 clk=~clk;
reg rst=0;
reg data=0;
wire flag_r,flag_c;
integer errors=0,samples=0;
RefModule r(.clk(clk),.rst(rst),.data(data),.flag(flag_r));
TopModule dut(.clk(clk),.rst(rst),.data(data),.flag(flag_c));
task check;begin samples=samples+1;if((flag_r !== flag_c)) errors=errors+1;end endtask
always @(posedge clk) begin #1; if(testing) check();end
always @(negedge clk) begin #1; if(testing) check();end
reg testing=0;integer i;
initial begin
repeat(3) @(negedge clk);
rst=1;
testing=1;
for(i=0;i<500;i=i+1) begin
@(negedge clk);
data=$urandom;
data=(8'b10110111 >> (7-(i%8))) & 1;
if(i==250) begin rst=0;#1;check();#1;rst=1; end
end
repeat(3) @(negedge clk);
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
