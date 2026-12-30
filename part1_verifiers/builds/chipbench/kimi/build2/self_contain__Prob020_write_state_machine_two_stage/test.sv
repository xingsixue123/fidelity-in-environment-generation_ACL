`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst,data;wire flag,rflag;integer errors=0,samples=0;
    RefModule refm(.*,.flag(rflag));TopModule dut(.*);
    initial begin rst=0;data=0;#2;@(negedge clk);rst=1;repeat(4)begin @(negedge clk);data=1;end
        repeat(800)begin @(negedge clk);data=$urandom;end #1 rst=0;#2;@(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if(flag!==rflag)errors=errors+1;end
    always @(negedge rst)begin #1;samples=samples+1;if(flag!==rflag)errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
