`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst_n=0;wire[3:0]Q,rQ;integer errors=0,samples=0,i;
 RefModule refm(.clk(clk),.rst_n(rst_n),.Q(rQ));TopModule dut(.clk(clk),.rst_n(rst_n),.Q(Q));
 always @(negedge clk)begin samples=samples+1;if(Q!==rQ)errors=errors+1;end
 initial begin repeat(2)@(posedge clk);@(posedge clk);rst_n<=1;for(i=0;i<100;i=i+1)begin@(posedge clk);if(i==44)rst_n<=0;if(i==46)rst_n<=1;end repeat(3)@(posedge clk);$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#5000;$display("TIMEOUT");$finish;end
endmodule
