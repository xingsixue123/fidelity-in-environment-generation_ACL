`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst_n,a;wire match,rmatch;integer errors=0,samples=0,i,j;
    RefModule refm(.*,.match(rmatch));TopModule dut(.*);
    initial begin rst_n=0;a=0;#2;@(negedge clk);rst_n=1;
        for(i=0;i<12;i=i+1)begin for(j=8;j>=0;j=j-1)begin @(negedge clk);a=(9'b011000110>>j)&1;end end
        repeat(600)begin @(negedge clk);a=$urandom;end #1 rst_n=0;#2;@(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if(match!==rmatch)errors=errors+1;end
    always @(negedge rst_n)begin #1;samples=samples+1;if(match!==rmatch)errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
