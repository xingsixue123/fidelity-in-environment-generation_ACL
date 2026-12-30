`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst_n,pass_request;wire [7:0] clock,rclock;wire red,yellow,green,rred,ryellow,rgreen;integer errors=0,samples=0;
    RefModule refm(.*,.clock(rclock),.red(rred),.yellow(ryellow),.green(rgreen));TopModule dut(.*);
    initial begin rst_n=0;pass_request=0;#2;@(negedge clk);rst_n=1;
        repeat(100)@(negedge clk);pass_request=1;repeat(5)@(negedge clk);pass_request=0;
        repeat(1000)begin @(negedge clk);pass_request=$urandom_range(0,19)==0;end #1 rst_n=0;#2;@(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if({clock,red,yellow,green}!=={rclock,rred,ryellow,rgreen})errors=errors+1;end
    always @(negedge rst_n)begin #1;samples=samples+1;if({clock,red,yellow,green}!=={rclock,rred,ryellow,rgreen})errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #30000;$display("TIMEOUT");$finish;end
endmodule
