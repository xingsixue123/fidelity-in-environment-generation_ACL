`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg clk=0;
reg rst=0;
reg signed_div_i=0;
reg [31:0] opdata1_i=0;
reg [31:0] opdata2_i=0;
reg start_i=0;
reg annul_i=0;
wire [63:0] result_o_ref,result_o_dut;
wire ready_o_ref,ready_o_dut;
RefModule oracle(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(result_o_ref),.ready_o(ready_o_ref));
TopModule dut(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(result_o_dut),.ready_o(ready_o_dut));

task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if({result_o_dut,ready_o_dut} !== {result_o_ref,ready_o_ref}) bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{result_o_ref,ready_o_ref},{result_o_dut,ready_o_dut});end
 end end endtask
task tick;begin #2;check;#3;clk=1;#1;check;#4;clk=0;#1;check;end endtask
 task reset_all;begin #2;rst=1;#1;check;tick;tick;#2;rst=0;#1;check;end endtask
 task pulse_reset;begin #2;rst=1;#1;check;rst=0;#1;check;end endtask
always @(posedge clk)begin #0.1;checking=1;end
initial begin
rst=0;#1;reset_all;
for(i=0;i<100;i=i+1)begin
 start_i=0;annul_i=0;tick;signed_div_i=i&1;
 case(i%10)0:begin opdata1_i=0;opdata2_i=7;end 1:begin opdata1_i=32'h80000000;opdata2_i=32'hffffffff;end
 2:begin opdata1_i=32'hffffffff;opdata2_i=2;end 3:begin opdata1_i=rng();opdata2_i=0;end
 4:begin opdata1_i=rng();opdata2_i=1;end default:begin opdata1_i=rng();opdata2_i=rng()|1;end endcase
 start_i=1;tick;for(j=1;j<=38;j=j+1)begin
 if(i%9==0&&j==18)pulse_reset;
 if(i%7==0&&j==12)begin annul_i=1;start_i=0;end
 if(i%7==0&&j==13)annul_i=0;
 if(i%11==0&&j==34)start_i=0;
 if(i%13==0&&j==32)begin signed_div_i=1;opdata1_i=32'h80000001;opdata2_i=1;end
 tick;end start_i=0;tick;end
 start_i=1;opdata1_i=32'hdeadbeef;opdata2_i=17;tick;repeat(12)tick;reset_all;start_i=0;repeat(40)tick;
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
