`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk;
reg rst;
reg signed_div_i;
reg [31:0] opdata1_i;
reg [31:0] opdata2_i;
reg start_i;
reg annul_i;
wire [63:0] result_o_ref, result_o_dut;
wire ready_o_ref, ready_o_dut;
RefModule u_ref(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(result_o_ref),.ready_o(ready_o_ref));
TopModule u_dut(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(result_o_dut),.ready_o(ready_o_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) for(j=0;j<64;j=j+1) if(result_o_ref[j] !== 1'bx && result_o_ref[j] !== result_o_dut[j]) bad=1;
if(1) if(ready_o_ref !== 1'bx && ready_o_ref !== ready_o_dut) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task step; begin #4 clk=1;#1;check;#4 clk=0;#1;check;end endtask
initial begin
clk=0;
rst=1;
signed_div_i=0;
opdata1_i=0;
opdata2_i=0;
start_i=0;
annul_i=0;
step;step;
rst=0;
#1;check;
opdata1_i=32'd100;opdata2_i=7;start_i=1;repeat(38) step;start_i=0;step;opdata2_i=0;start_i=1;repeat(5) step;start_i=0;step;opdata1_i=-100;opdata2_i=7;signed_div_i=1;start_i=1;repeat(37) step;start_i=0;step;opdata1_i=345;opdata2_i=13;start_i=1;repeat(8) step;annul_i=1;step;annul_i=0;start_i=0;step;opdata1_i=32'd123456;opdata2_i=13;start_i=1;step;repeat(10) step;start_i=0;repeat(25) step;repeat(8) begin opdata1_i=$urandom;opdata2_i=$urandom|1;signed_div_i=$urandom;start_i=1;step;repeat(35) begin opdata1_i=$urandom;opdata2_i=$urandom;signed_div_i=$urandom;step;end start_i=0;step;end
repeat(400) begin
signed_div_i=$urandom;
opdata1_i=$urandom;
opdata2_i=$urandom;
start_i=$urandom;
annul_i=$urandom;
step;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
