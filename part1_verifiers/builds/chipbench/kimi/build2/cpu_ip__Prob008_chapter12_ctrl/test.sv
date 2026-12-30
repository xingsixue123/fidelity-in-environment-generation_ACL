`timescale 1ns/1ps
module tb;
    logic clk=0;always #5 clk=~clk;logic rst;logic [31:0] excepttype_i,cp0_epc_i;logic stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem;
    wire [31:0] new_pc,rnew_pc;wire flush,rflush;wire [5:0] stall,rstall;integer errors=0,samples=0,i;
    RefModule refm(.*,.new_pc(rnew_pc),.flush(rflush),.stall(rstall));TopModule dut(.*);
    initial begin rst=1;excepttype_i=0;cp0_epc_i=0;stallreq_from_if=0;stallreq_from_id=0;stallreq_from_ex=0;stallreq_from_mem=0;
        @(negedge clk);rst=0;
        for(i=0;i<20;i=i+1)begin @(negedge clk);excepttype_i=i;cp0_epc_i=$urandom;end
        repeat(600)begin @(negedge clk);rst=$urandom_range(0,9)==0;excepttype_i=($urandom_range(0,3)==0)?$urandom:0;cp0_epc_i=$urandom;{stallreq_from_mem,stallreq_from_ex,stallreq_from_id,stallreq_from_if}=$urandom;end
        @(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if({new_pc,flush,stall}!=={rnew_pc,rflush,rstall})errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #30000;$display("TIMEOUT");$finish;end
endmodule
