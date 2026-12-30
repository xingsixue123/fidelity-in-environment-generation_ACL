`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst_n;wire [3:0] gray_out,rgray_out;integer errors=0,samples=0;
    RefModule refm(.*,.gray_out(rgray_out));TopModule dut(.*);
    initial begin rst_n=0;#2;@(negedge clk);rst_n=1;repeat(100)@(negedge clk);#1 rst_n=0;#2;@(negedge clk);rst_n=1;repeat(40)@(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if(gray_out!==rgray_out)errors=errors+1;end
    always @(negedge rst_n)begin #1;samples=samples+1;if(gray_out!==rgray_out)errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
