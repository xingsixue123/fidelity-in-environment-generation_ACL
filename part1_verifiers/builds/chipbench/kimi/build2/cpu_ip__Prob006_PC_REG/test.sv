`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst;logic [5:0] stall;logic flush;logic [31:0] new_pc;logic branch_flag_i;logic [31:0] branch_target_address_i;wire [31:0] pc,rpc;wire ce,rce;integer errors=0,samples=0;
    RefModule refm(.*,.pc(rpc),.ce(rce));TopModule dut(.*);
    initial begin rst=1;stall=0;flush=0;new_pc=0;branch_flag_i=0;branch_target_address_i=0;repeat(2)@(negedge clk);rst=0;
        repeat(4)@(negedge clk);flush=1;new_pc=32'h100;stall=1;@(negedge clk);flush=0;stall=0;branch_flag_i=1;branch_target_address_i=32'h234;@(negedge clk);branch_flag_i=0;
        repeat(700)begin @(negedge clk);stall=$urandom;flush=$urandom_range(0,15)==0;new_pc=$urandom;branch_flag_i=$urandom_range(0,3)==0;branch_target_address_i=$urandom;rst=$urandom_range(0,99)==0;end
        @(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if({pc,ce}!=={rpc,rce})errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
