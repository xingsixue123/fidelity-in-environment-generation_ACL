`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst_n,data;wire match,not_match,rmatch,rnot_match;integer errors=0,samples=0,i;
    RefModule refm(.*,.match(rmatch),.not_match(rnot_match));TopModule dut(.*);
    initial begin rst_n=0;data=0;#2;@(negedge clk);rst_n=1;
        for(i=0;i<6;i=i+1)begin @(negedge clk);data=6'b011100>>(5-i);end
        for(i=0;i<6;i=i+1)begin @(negedge clk);data=6'b111111>>(5-i);end
        repeat(600)begin @(negedge clk);data=$urandom;end #1 rst_n=0;#2;@(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if({match,not_match}!=={rmatch,rnot_match})errors=errors+1;end
    always @(negedge rst_n)begin #1;samples=samples+1;if({match,not_match}!=={rmatch,rnot_match})errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
