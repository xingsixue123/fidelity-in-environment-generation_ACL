`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic [3:0] A_in,B_in;logic C_1;wire [3:0] S,rS;wire CO,rCO;integer errors=0,samples=0,i;
    RefModule refm(.*,.S(rS),.CO(rCO));TopModule dut(.*);
    initial begin A_in=0;B_in=0;C_1=0;for(i=0;i<512;i=i+1)begin @(negedge clk);{A_in,B_in,C_1}=i;end @(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if({S,CO}!=={rS,rCO})errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
