`timescale 1ns/1ps
module tb;
 reg clk=0,rst;reg [5:0] stall;reg flush,branch_flag_i;reg [31:0] new_pc,branch_target_address_i;
 wire [31:0] pc,rpc;wire ce,rce;integer errors=0,samples=0,i;
 always #5 clk=~clk;
 RefModule refd(clk,rst,stall,flush,new_pc,branch_flag_i,branch_target_address_i,rpc,rce);
 TopModule dut(clk,rst,stall,flush,new_pc,branch_flag_i,branch_target_address_i,pc,ce);
 task check;begin #1;samples=samples+1;if({pc,ce}!=={rpc,rce})errors=errors+1;end endtask
 task edgecheck;begin @(posedge clk);check;end endtask
 initial begin
  rst=1;stall=0;flush=0;new_pc=0;branch_flag_i=0;branch_target_address_i=0;edgecheck;edgecheck;
  @(negedge clk)rst=0;edgecheck;edgecheck;
  for(i=0;i<300;i=i+1)begin @(negedge clk);rst=($urandom%20==0);stall=$urandom;flush=($urandom%5==0);branch_flag_i=$urandom;new_pc=$urandom;branch_target_address_i=$urandom;edgecheck;end $finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
