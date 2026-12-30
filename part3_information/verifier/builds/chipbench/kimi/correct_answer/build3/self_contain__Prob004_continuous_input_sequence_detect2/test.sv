`timescale 1ns/1ps
module tb;
  reg clk=0;always #5 clk=~clk;reg rst_n,data,data_valid;wire match,rmatch;integer errors=0,samples=0,i,j;
  reg [3:0] pattern=4'b0110;
  RefModule refdut(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(rmatch));TopModule dut(.*);
  task tick;begin @(posedge clk);#1;samples=samples+1;if(match!==rmatch)errors=errors+1;end endtask
  initial begin rst_n=0;data=0;data_valid=0;#1;samples=samples+1;if(match!==rmatch)errors=errors+1;tick;rst_n=1;
    for(j=0;j<3;j=j+1)begin data_valid=1;for(i=3;i>=0;i=i-1)begin data=pattern[i];tick;end data_valid=0;tick;data_valid=1;tick;end
    for(i=0;i<500;i=i+1)begin data=$urandom;data_valid=$urandom;if(i%89==0)rst_n=0;else if(i%89==2)rst_n=1;tick;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
