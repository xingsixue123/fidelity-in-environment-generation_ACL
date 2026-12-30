`timescale 1ns/1ps
module tb;
reg clk=0; always #5 clk=~clk;
reg rst=1;
reg signed_div_i=0;
reg [31:0] opdata1_i=0;
reg [31:0] opdata2_i=0;
reg start_i=0;
reg annul_i=0;
wire [63:0] result_o_r,result_o_c;
wire ready_o_r,ready_o_c;
integer errors=0,samples=0;
RefModule r(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(result_o_r),.ready_o(ready_o_r));
TopModule dut(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(result_o_c),.ready_o(ready_o_c));
task check;begin samples=samples+1;if((result_o_r !== result_o_c) || (ready_o_r !== ready_o_c)) errors=errors+1;end endtask
always @(posedge clk) begin #1; if(testing) check();end
always @(negedge clk) begin #1; if(testing) check();end
reg testing=0;integer i;
initial begin
repeat(3) @(negedge clk);
rst=0;
testing=1;
for(i=0;i<500;i=i+1) begin
@(negedge clk);
signed_div_i=$urandom;
opdata1_i=$urandom;
opdata2_i=$urandom;
start_i=$urandom;
annul_i=$urandom;
start_i=(i%90<40)||(i%90>=50&&i%90<89);
annul_i=(i%180==110);
if(i%90<50) begin
 opdata1_i=(i/90)%3==2?32'hf0000001:32'hc0000000;
 opdata2_i=(i/90)%3==0?0:(i/90)%3==1?32'd7:32'd3;
 signed_div_i=(i/90)%3!=2;
end else begin
 opdata1_i=32'h80000000;
 opdata2_i=32'hffffffff;
 signed_div_i=1;
end
if(i==250 || i==251) rst=1; else rst=0;
end
repeat(3) @(negedge clk);
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
