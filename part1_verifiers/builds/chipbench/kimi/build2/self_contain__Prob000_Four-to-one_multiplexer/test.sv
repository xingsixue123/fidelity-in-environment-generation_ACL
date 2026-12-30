`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic [1:0] d0,d1,d2,d3,sel;wire [1:0] mux_out,rmux_out;integer errors=0,samples=0,i;
    RefModule refm(.*,.mux_out(rmux_out));TopModule dut(.*);
    initial begin d0=3;d1=2;d2=1;d3=0;sel=0;for(i=0;i<1000;i=i+1)begin @(negedge clk);d0=$urandom;d1=$urandom;d2=$urandom;d3=$urandom;sel=i;end @(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if(mux_out!==rmux_out)errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
