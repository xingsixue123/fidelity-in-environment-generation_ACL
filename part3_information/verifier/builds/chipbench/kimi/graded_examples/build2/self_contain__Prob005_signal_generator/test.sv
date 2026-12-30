`timescale 1ns/1ps
module tb;reg clk=0,rst_n;reg[1:0]wave_choice;wire[4:0]wave,rwave;integer errors=0,samples=0,i;always #5 clk=~clk;
TopModule dut(clk,rst_n,wave_choice,wave);RefModule refm(clk,rst_n,wave_choice,rwave);
initial begin rst_n=0;wave_choice=0;@(negedge clk);#1;samples=1;if(wave!==rwave)errors=1;rst_n=1;
 for(i=0;i<800;i=i+1)begin case((i/37)%4) 0:wave_choice=0;1:wave_choice=1;2:wave_choice=2;default:wave_choice=$urandom;endcase
  if(i%197==0)rst_n=0;else rst_n=1;@(posedge clk);#1;samples=samples+1;if(wave!==rwave)errors=errors+1;@(negedge clk);end $finish;end
initial begin #25000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
