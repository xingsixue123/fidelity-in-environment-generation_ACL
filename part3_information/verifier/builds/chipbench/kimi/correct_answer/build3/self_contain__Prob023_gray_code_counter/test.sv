`timescale 1ns/1ps
module tb;
  reg clk=0;always #5 clk=~clk;reg rst_n;wire[3:0]gray_out,rgray_out;integer errors=0,samples=0,i;
  RefModule refdut(.clk(clk),.rst_n(rst_n),.gray_out(rgray_out));TopModule dut(.*);
  task tick;begin @(posedge clk);#1;samples=samples+1;if(gray_out!==rgray_out)errors=errors+1;end endtask
  initial begin rst_n=0;#1;samples=samples+1;if(gray_out!==rgray_out)errors=errors+1;tick;rst_n=1;for(i=0;i<100;i=i+1)begin if(i==43)rst_n=0;if(i==46)rst_n=1;tick;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
