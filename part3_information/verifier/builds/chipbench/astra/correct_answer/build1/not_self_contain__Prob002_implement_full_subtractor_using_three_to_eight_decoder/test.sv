`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg A=0;
reg B=0;
reg Ci=0;
wire D_ref,D_dut;
wire Co_ref,Co_dut;
RefModule oracle(.A(A),.B(B),.Ci(Ci),.D(D_ref),.Co(Co_ref));
TopModule dut(.A(A),.B(B),.Ci(Ci),.D(D_dut),.Co(Co_dut));

task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if({D_dut,Co_dut} !== {D_ref,Co_ref}) bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{D_ref,Co_ref},{D_dut,Co_dut});end
 end end endtask
initial begin
#1;A='1;B='1;Ci='1;#1;A=0;B=0;Ci=0;#1;checking=1;
for(i=0;i<32;i=i+1) begin {A,B,Ci}=i^(i>>1); #2; check; end
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
