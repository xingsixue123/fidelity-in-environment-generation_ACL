`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst_n,set;logic [3:0] set_num;wire zero,rzero;wire [3:0] number,rnumber;integer errors=0,samples=0;
    RefModule refm(.*,.zero(rzero),.number(rnumber));TopModule dut(.*);
    initial begin rst_n=0;set=0;set_num=0;#2;@(negedge clk);rst_n=1;
        repeat(600)begin @(negedge clk);set=$urandom_range(0,7)==0;set_num=$urandom;end #1 rst_n=0;#2;@(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if({zero,number}!=={rzero,rnumber})errors=errors+1;end
    always @(negedge rst_n)begin #1;samples=samples+1;if({zero,number}!=={rzero,rnumber})errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
