`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst_n;logic [7:0] a,b,c;wire [7:0] d,rd;integer errors=0,samples=0;
    RefModule refm(.*,.d(rd));TopModule dut(.*);
    initial begin rst_n=0;a=0;b=0;c=0;#2;@(negedge clk);rst_n=1;
        repeat(700)begin @(negedge clk);a=$urandom;b=$urandom;c=$urandom;end #1 rst_n=0;#2;@(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if(d!==rd)errors=errors+1;end
    always @(negedge rst_n)begin #1;samples=samples+1;if(d!==rd)errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
