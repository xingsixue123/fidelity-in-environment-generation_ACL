`timescale 1ns/1ps
module tb;
    reg clk=0,rst_n=0;
    wire [3:0] rg,dg;
    integer errors=0,samples=0;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst_n(rst_n),.gray_out(rg));TopModule d(.clk(clk),.rst_n(rst_n),.gray_out(dg));
    always @(posedge clk or negedge clk or negedge rst_n)begin #1;samples=samples+1;if(rg!==(rg^dg^rg))errors=errors+1;end
    initial begin #7 rst_n=1;repeat(100)@(negedge clk);rst_n=0;#2;@(negedge clk);rst_n=1;repeat(50)@(negedge clk);#2 $finish;end
    initial begin #5000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
