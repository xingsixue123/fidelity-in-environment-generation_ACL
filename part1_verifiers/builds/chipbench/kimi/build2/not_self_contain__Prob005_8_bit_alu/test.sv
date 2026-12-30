`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic [7:0] in_A,in_B;logic [1:0] in_operation;wire [7:0] out_c,rout_c;integer errors=0,samples=0,i;
    RefModule refm(.*,.out_c(rout_c));TopModule dut(.*);
    initial begin in_A=0;in_B=0;in_operation=0;for(i=0;i<1000;i=i+1)begin @(negedge clk);in_A=$urandom;in_B=$urandom;in_operation=i;end @(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if(out_c!==rout_c)errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
