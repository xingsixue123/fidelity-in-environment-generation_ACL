`timescale 1ns/1ps
module tb;
reg clk_in=0; always #5 clk_in=~clk_in;
reg rst=0;
wire clk_out_r,clk_out_c;
integer errors=0,samples=0;
RefModule r(.clk_in(clk_in),.rst(rst),.clk_out(clk_out_r));
TopModule dut(.clk_in(clk_in),.rst(rst),.clk_out(clk_out_c));
task check;begin samples=samples+1;if((clk_out_r !== clk_out_c)) errors=errors+1;end endtask
always @(posedge clk_in) begin #1; if(testing) check();end
always @(negedge clk_in) begin #1; if(testing) check();end
reg testing=0;integer i;
initial begin
repeat(3) @(negedge clk_in);
rst=1;
testing=1;
for(i=0;i<1200;i=i+1) begin
@(negedge clk_in);
if(i==600) begin rst=0;#1;check();#1;rst=1; end
end
repeat(3) @(negedge clk_in);
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
