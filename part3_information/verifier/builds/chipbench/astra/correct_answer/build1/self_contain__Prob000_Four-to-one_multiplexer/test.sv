`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg [1:0] d0=0;
reg [1:0] d1=0;
reg [1:0] d2=0;
reg [1:0] d3=0;
reg [1:0] sel=0;
wire [1:0] mux_out_ref,mux_out_dut;
RefModule oracle(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_ref));
TopModule dut(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_dut));

task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if({mux_out_dut} !== {mux_out_ref}) bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{mux_out_ref},{mux_out_dut});end
 end end endtask
initial begin
#1;d0='1;d1='1;d2='1;d3='1;sel='1;#1;d0=0;d1=0;d2=0;d3=0;sel=0;#1;checking=1;
for(i=0;i<1024;i=i+1) begin {sel,d3,d2,d1,d0}=i; #2; check; end
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
