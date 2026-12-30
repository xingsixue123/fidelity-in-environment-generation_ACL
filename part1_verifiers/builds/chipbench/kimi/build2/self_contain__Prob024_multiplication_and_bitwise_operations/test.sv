`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic [7:0] A;wire [15:0] B,rB;integer errors=0,samples=0,i;
    RefModule refm(.*,.B(rB));TopModule dut(.*);
    initial begin A=0;for(i=0;i<256;i=i+1)begin @(negedge clk);A=i;end @(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if(B!==rB)errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
