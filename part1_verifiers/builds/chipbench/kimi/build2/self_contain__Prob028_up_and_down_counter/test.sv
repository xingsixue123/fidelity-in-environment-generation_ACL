`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst_n,mode;wire [3:0] number,rnumber;wire zero,rzero;integer errors=0,samples=0;
    RefModule refm(.*,.number(rnumber),.zero(rzero));TopModule dut(.*);
    initial begin rst_n=0;mode=1;#2;@(negedge clk);rst_n=1;
        repeat(500)begin @(negedge clk);mode=$urandom_range(0,5)!=0;end #1 rst_n=0;#2;@(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if({number,zero}!=={rnumber,rzero})errors=errors+1;end
    always @(negedge rst_n)begin #1;samples=samples+1;if({number,zero}!=={rnumber,rzero})errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
