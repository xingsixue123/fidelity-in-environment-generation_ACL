`timescale 1ps/1ps
module tb;
  logic clk=0,rst;logic[5:0]stall;logic flush;logic[31:0]new_pc,branch_target_address_i;logic branch_flag_i;
  wire[31:0]pc,rpc;wire ce,rce;integer errors=0,samples=0,k;
  always #5 clk=~clk;
  RefModule refm(clk,rst,stall,flush,new_pc,branch_flag_i,branch_target_address_i,pc,ce);
  TopModule dut(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(rpc),.ce(rce));
  always@(posedge clk)begin#1;if($time>10)begin samples=samples+1;if({pc,ce}!=={rpc,rce})errors=errors+1;end end
  task drive;begin@(negedge clk);stall=$urandom;flush=$urandom_range(0,4)==0;new_pc=$urandom;branch_flag_i=$urandom_range(0,2)==0;branch_target_address_i=$urandom;end endtask
  initial begin rst=1;stall=0;flush=0;new_pc=0;branch_flag_i=0;branch_target_address_i=0;
    repeat(2)@(negedge clk);rst=0;
    drive;stall=0;flush=0;branch_flag_i=0;
    drive;stall=0;flush=0;branch_flag_i=0;
    drive;stall=6'b1;flush=0;branch_flag_i=1;
    drive;stall=6'b1;flush=1;new_pc=32'h1234;
    for(k=0;k<500;k=k+1)begin drive;if(k%97==0)rst=1;else rst=0;end
    @(negedge clk);$finish;end
  initial begin#200000;$display("TIMEOUT");$finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
