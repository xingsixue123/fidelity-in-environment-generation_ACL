`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg [7:0] in_A=0;
reg [7:0] in_B=0;
reg [1:0] in_operation=0;
wire [7:0] out_c_ref,out_c_dut;
RefModule oracle(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c_ref));
TopModule dut(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c_dut));

task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if({out_c_dut} !== {out_c_ref}) bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{out_c_ref},{out_c_dut});end
 end end endtask
initial begin
#1;in_A='1;in_B='1;in_operation='1;#1;in_A=0;in_B=0;in_operation=0;#1;checking=1;
for(i=0;i<262144;i=i+1) begin {in_operation,in_A,in_B}=i; #2; check; end
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
