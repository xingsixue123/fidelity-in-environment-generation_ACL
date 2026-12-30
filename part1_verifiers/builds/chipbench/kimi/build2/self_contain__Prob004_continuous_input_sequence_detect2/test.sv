`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst_n,data,data_valid;wire match,rmatch;integer errors=0,samples=0,i;
    RefModule refm(.*,.match(rmatch));TopModule dut(.*);
    initial begin rst_n=0;data=0;data_valid=0;#2;@(negedge clk);rst_n=1;
        repeat(4)begin @(negedge clk);data_valid=1;data=0;@(negedge clk);data=1;@(negedge clk);data=1;@(negedge clk);data=0;end
        repeat(800)begin @(negedge clk);data=$urandom;data_valid=$urandom_range(0,3)!=0;end #1 rst_n=0;#2;@(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if(match!==rmatch)errors=errors+1;end
    always @(negedge rst_n)begin #1;samples=samples+1;if(match!==rmatch)errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
