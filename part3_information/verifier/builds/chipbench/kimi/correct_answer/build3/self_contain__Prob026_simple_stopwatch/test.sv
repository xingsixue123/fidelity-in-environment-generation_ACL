`timescale 1ns/1ps
module tb;
  reg clk=0;always #5 clk=~clk;reg rst_n;wire[5:0]second,minute,rsecond,rminute;integer errors=0,samples=0,i;
  RefModule refdut(.clk(clk),.rst_n(rst_n),.second(rsecond),.minute(rminute));TopModule dut(.*);
  task tick;begin @(posedge clk);#1;samples=samples+1;if({second,minute}!=={rsecond,rminute})errors=errors+1;end endtask
  initial begin rst_n=0;#1;samples=samples+1;if({second,minute}!=={rsecond,rminute})errors=errors+1;tick;rst_n=1;for(i=0;i<3800;i=i+1)begin if(i==123)rst_n=0;if(i==126)rst_n=1;tick;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
