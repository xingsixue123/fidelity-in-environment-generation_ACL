`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst=1;reg[5:0]stall=0;reg flush=0;reg[31:0]new_pc=0,branch_target_address_i=0;reg branch_flag_i=0;
 wire[31:0]pc,rpc;wire ce,rce;integer errors=0,samples=0,i;
 RefModule refm(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(rpc),.ce(rce));
 TopModule dut(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc),.ce(ce));
 always @(negedge clk)begin samples=samples+1;if({pc,ce}!=={rpc,rce})errors=errors+1;end
 initial begin
  repeat(2)@(posedge clk);@(posedge clk);rst<=0;
  repeat(3)@(posedge clk);
  @(posedge clk);stall<=1;branch_flag_i<=1;branch_target_address_i<=32'h100;
  repeat(2)@(posedge clk);
  @(posedge clk);flush<=1;new_pc<=32'h200;
  @(posedge clk);flush<=0;stall<=0;
  for(i=0;i<400;i=i+1)begin@(posedge clk);stall<=$urandom;flush<=$urandom_range(0,7)==0;branch_flag_i<=$urandom;new_pc<=$urandom;branch_target_address_i<=$urandom;if(i==211)rst<=1;if(i==213)rst<=0;end
  repeat(2)@(posedge clk);$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#100000;$display("TIMEOUT");$finish;end
endmodule
