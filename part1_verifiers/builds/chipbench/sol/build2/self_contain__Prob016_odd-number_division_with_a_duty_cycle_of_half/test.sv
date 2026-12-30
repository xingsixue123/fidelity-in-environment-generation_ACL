`timescale 1ns/1ps
module tb;
reg clk_in=0; always #5 clk_in=~clk_in;
reg rst_n=0;
wire clk_out7_r,clk_out7_c;
integer errors=0,samples=0;
RefModule r(.clk_in(clk_in),.rst_n(rst_n),.clk_out7(clk_out7_r));
TopModule dut(.clk_in(clk_in),.rst_n(rst_n),.clk_out7(clk_out7_c));
task check;begin samples=samples+1;if((clk_out7_r !== clk_out7_c)) errors=errors+1;end endtask
always @(posedge clk_in) begin #1; if(testing) check();end
always @(negedge clk_in) begin #1; if(testing) check();end
reg testing=0;integer i;
initial begin
repeat(3) @(negedge clk_in);
rst_n=1;
testing=1;
for(i=0;i<300;i=i+1) begin
@(negedge clk_in);
if(i==150) begin rst_n=0;#1;check();#1;rst_n=1; end
end
repeat(3) @(negedge clk_in);
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
