`timescale 1ns/1ps
module tb;
reg clk=0,rst;reg[5:0]stall;reg flush,branch_flag_i;reg[31:0]new_pc,branch_target_address_i;wire[31:0]pr,pd;wire cer,ced;integer errors=0,samples=0,i;
always #5 clk=~clk;RefModule refm(clk,rst,stall,flush,new_pc,branch_flag_i,branch_target_address_i,pr,cer);TopModule dut(clk,rst,stall,flush,new_pc,branch_flag_i,branch_target_address_i,pd,ced);
always @(posedge clk or negedge clk)begin #1;if(!$isunknown(pr))begin samples=samples+1;if({pr,cer}!={pd,ced})errors=errors+1;end end
initial begin rst=1;stall=0;flush=0;new_pc=0;branch_flag_i=0;branch_target_address_i=0;repeat(2)@(negedge clk);rst=0;for(i=0;i<1000;i=i+1)begin @(negedge clk);stall=$urandom;flush=$urandom;branch_flag_i=$urandom;new_pc=$urandom;branch_target_address_i=$urandom;end $finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
