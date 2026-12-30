`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst_n; reg [7:0] a,b,c; wire [7:0] d,rd; integer errors=0,samples=0,i;
  RefModule refdut(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(rd)); TopModule dut(.*);
  task tick;begin @(posedge clk);#1;samples=samples+1;if(d !== rd)errors=errors+1;end endtask
  initial begin
    rst_n=0;a=0;b=0;c=0;#1;samples=samples+1;if(d!==rd)errors=errors+1;tick;rst_n=1;
    a=9;b=3;c=7;tick;a=1;b=8;c=4;tick;tick;
    for(i=0;i<300;i=i+1)begin a=$urandom;b=$urandom;c=$urandom;if(i%47==0)rst_n=0;else if(i%47==2)rst_n=1;tick;end
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
