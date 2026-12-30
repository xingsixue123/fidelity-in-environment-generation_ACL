`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst,d1,d2,sel;wire out1,out2,out3,rout1,rout2,rout3;integer errors=0,samples=0,i;
    RefModule refm(.*,.out1(rout1),.out2(rout2),.out3(rout3));TopModule dut(.*);
    initial begin rst=0;d1=0;d2=0;sel=0;#2;@(negedge clk);rst=1;
        repeat(3)begin @(negedge clk);d1=1;end @(negedge clk);d1=0;repeat(2)@(negedge clk);
        sel=1;repeat(3)begin @(negedge clk);d2=1;end @(negedge clk);d2=0;repeat(2)@(negedge clk);
        repeat(800)begin @(negedge clk);d1=$urandom_range(0,3)==0;d2=$urandom_range(0,3)==0;sel=$urandom;end #1 rst=0;#2;@(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if({out1,out2,out3}!=={rout1,rout2,rout3})errors=errors+1;end
    always @(negedge rst)begin #1;samples=samples+1;if({out1,out2,out3}!=={rout1,rout2,rout3})errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
