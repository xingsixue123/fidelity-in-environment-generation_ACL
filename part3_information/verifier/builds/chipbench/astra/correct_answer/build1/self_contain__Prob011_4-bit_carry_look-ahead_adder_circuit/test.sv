`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg [3:0] A_in=0;
reg [3:0] B_in=0;
reg C_1=0;
wire [3:0] S_ref,S_dut;
wire CO_ref,CO_dut;
RefModule oracle(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_ref),.CO(CO_ref));
TopModule dut(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_dut),.CO(CO_dut));

task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if({S_dut,CO_dut} !== {S_ref,CO_ref}) bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{S_ref,CO_ref},{S_dut,CO_dut});end
 end end endtask
initial begin
#1;A_in='1;B_in='1;C_1='1;#1;A_in=0;B_in=0;C_1=0;#1;checking=1;
for(i=0;i<512;i=i+1) begin {A_in,B_in,C_1}=i; #2; check; end
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
