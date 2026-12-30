`timescale 1ns/1ps
module tb;
reg clk=0,rst;reg[5:0]stall;reg flush,branch_flag_i;reg[31:0]new_pc,branch_target_address_i;
wire[31:0]pc,rpc;wire ce,rce;integer errors=0,samples=0,i;
always #5 clk=~clk;
TopModule dut(clk,rst,stall,flush,new_pc,branch_flag_i,branch_target_address_i,pc,ce);
RefModule refm(clk,rst,stall,flush,new_pc,branch_flag_i,branch_target_address_i,rpc,rce);
task check;begin #1;samples=samples+1;if({pc,ce}!=={rpc,rce})errors=errors+1;end endtask
initial begin rst=1;stall=0;flush=0;new_pc=0;branch_flag_i=0;branch_target_address_i=0;
 repeat(2)begin @(posedge clk);check;end
 @(negedge clk);rst=0;
 for(i=0;i<500;i=i+1)begin
  stall=$urandom;flush=($urandom%7==0);branch_flag_i=($urandom%3==0);
  new_pc=$urandom;branch_target_address_i=$urandom;rst=($urandom%41==0);
  @(posedge clk);check;@(negedge clk);
 end
 $finish;end
initial begin #20000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
