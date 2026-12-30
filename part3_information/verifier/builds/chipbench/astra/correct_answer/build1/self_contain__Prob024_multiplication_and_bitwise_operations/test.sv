`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg [7:0] A=0;
wire [15:0] B_ref,B_dut;
RefModule oracle(.A(A),.B(B_ref));
TopModule dut(.A(A),.B(B_dut));

task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if({B_dut} !== {B_ref}) bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{B_ref},{B_dut});end
 end end endtask
initial begin
#1;A='1;#1;A=0;#1;checking=1;
for(i=0;i<256;i=i+1) begin A=i; #2; check; end
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
