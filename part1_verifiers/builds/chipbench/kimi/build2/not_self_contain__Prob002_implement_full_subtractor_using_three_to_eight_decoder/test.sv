`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic A,B,Ci;wire D,Co,rD,rCo;integer errors=0,samples=0,i;
    RefModule refm(.*,.D(rD),.Co(rCo));TopModule dut(.*);
    initial begin A=0;B=0;Ci=0;for(i=0;i<8;i=i+1)begin @(negedge clk);{A,B,Ci}=i;end repeat(100)begin @(negedge clk);{A,B,Ci}=$urandom;end @(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if({D,Co}!=={rD,rCo})errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
