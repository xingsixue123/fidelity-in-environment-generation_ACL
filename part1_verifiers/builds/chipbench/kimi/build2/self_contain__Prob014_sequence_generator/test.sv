`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst_n;wire data,rdata;integer errors=0,samples=0;
    RefModule refm(.*,.data(rdata));TopModule dut(.*);
    initial begin rst_n=0;#2;@(negedge clk);rst_n=1;repeat(100)@(negedge clk);#1 rst_n=0;#2;@(negedge clk);rst_n=1;repeat(30)@(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if(data!==rdata)errors=errors+1;end
    always @(negedge rst_n)begin #1;samples=samples+1;if(data!==rdata)errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
