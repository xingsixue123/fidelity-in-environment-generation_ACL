`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst,flush,branch_flag_i; reg [5:0] stall; reg [31:0] new_pc,branch_target_address_i;
  wire [31:0] pc,rpc; wire ce,rce; integer errors=0,samples=0,i;
  RefModule refdut(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(rpc),.ce(rce)); TopModule dut(.*);
  task tick;begin @(posedge clk);#1;samples=samples+1;if({pc,ce} !== {rpc,rce})errors=errors+1;end endtask
  initial begin
    rst=1;stall=0;flush=0;new_pc=0;branch_flag_i=0;branch_target_address_i=0;tick;tick;
    rst=0;tick;tick;
    stall=6'b1;branch_flag_i=1;branch_target_address_i=32'h100;tick;
    flush=1;new_pc=32'h200;tick;
    flush=0;stall=0;tick;
    branch_target_address_i=32'hfffffffc;tick;
    branch_flag_i=0;tick;
    for(i=0;i<300;i=i+1)begin rst=($urandom_range(0,39)==0);stall=$urandom;flush=$urandom;new_pc=$urandom;branch_flag_i=$urandom;branch_target_address_i=$urandom;tick;end
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
