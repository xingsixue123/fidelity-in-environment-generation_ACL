`timescale 1ns/1ps
module tb;reg clk=0,rst_n,data;wire match,not_match,rmatch,rnot;integer errors=0,samples=0,i;reg[5:0]p;always #5 clk=~clk;
TopModule dut(clk,rst_n,data,match,not_match);RefModule refm(clk,rst_n,data,rmatch,rnot);
task check;begin #1;samples=samples+1;if({match,not_match}!=={rmatch,rnot})errors=errors+1;end endtask
initial begin rst_n=0;data=0;p=6'b011100;#1;check;@(negedge clk);rst_n=1;
 for(i=0;i<600;i=i+1)begin case((i/6)%4)0:data=p[5-(i%6)];1:begin p=6'b011101;data=p[5-(i%6)];end 2:begin p=6'b111111;data=p[5-(i%6)];end default:begin p=6'b011100;data=$urandom;end endcase
  if(i%137==0)rst_n=0;else rst_n=1;#1;check;@(posedge clk);check;@(negedge clk);end $finish;end
initial begin #20000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
