`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst_n,a;wire match,rmatch;integer errors=0,samples=0,i;
    RefModule refm(.*,.match(rmatch));TopModule dut(.*);
    task drive(input [7:0] value);integer k;begin for(k=7;k>=0;k=k-1)begin @(negedge clk);a=value[k];end end endtask
    initial begin rst_n=0;a=0;#2;@(negedge clk);rst_n=1;drive(8'h71);drive(8'h71);
        for(i=0;i<600;i=i+1)begin @(negedge clk);a=$urandom;if(i%97==0)begin #1 rst_n=0;#2 rst_n=1;end end
        @(negedge clk);rst_n=0;#2;@(negedge clk);$finish;end
    always @(posedge clk or negedge rst_n)if(!rst_n)begin #1;samples=samples+1;if({match}!=={rmatch})errors=errors+1;end else begin #1;samples=samples+1;if(match!==rmatch)errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
