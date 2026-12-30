`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst_n;logic [9:0] money;logic set,boost;wire [9:0] remain,rremain;wire yellow,red,ryellow,rred;integer errors=0,samples=0;
    RefModule refm(.*,.remain(rremain),.yellow(ryellow),.red(rred));TopModule dut(.*);
    initial begin rst_n=0;money=0;set=0;boost=0;#2;@(negedge clk);rst_n=1;
        @(negedge clk);set=1;money=12;@(negedge clk);set=0;repeat(30)@(negedge clk);
        repeat(800)begin @(negedge clk);set=$urandom_range(0,7)==0;money=$urandom;boost=$urandom;end #1 rst_n=0;#2;@(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if({remain,yellow,red}!=={rremain,ryellow,rred})errors=errors+1;end
    always @(negedge rst_n)begin #1;samples=samples+1;if({remain,yellow,red}!=={rremain,ryellow,rred})errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
