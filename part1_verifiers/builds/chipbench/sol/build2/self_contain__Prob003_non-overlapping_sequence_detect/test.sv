`timescale 1ns/1ps
module tb;
reg clk=0; always #5 clk=~clk;
reg rst_n=0;
reg data=0;
wire match_r,match_c;
wire not_match_r,not_match_c;
integer errors=0,samples=0;
RefModule r(.clk(clk),.rst_n(rst_n),.data(data),.match(match_r),.not_match(not_match_r));
TopModule dut(.clk(clk),.rst_n(rst_n),.data(data),.match(match_c),.not_match(not_match_c));
task check;begin samples=samples+1;if((match_r !== match_c) || (not_match_r !== not_match_c)) errors=errors+1;end endtask
always @(posedge clk) begin #1; if(testing) check();end
always @(negedge clk) begin #1; if(testing) check();end
reg testing=0;integer i;
initial begin
repeat(3) @(negedge clk);
rst_n=1;
testing=1;
for(i=0;i<500;i=i+1) begin
@(negedge clk);
data=$urandom;
data=(6'b011100 >> (5-(i%6))) & 1;
if(i==250) begin rst_n=0;#1;check();#1;rst_n=1; end
end
repeat(3) @(negedge clk);
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
