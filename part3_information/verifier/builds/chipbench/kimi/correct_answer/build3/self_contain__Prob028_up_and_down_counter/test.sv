`timescale 1ns/1ps
module tb;
  reg clk=0;always #5 clk=~clk;reg rst_n,mode;wire zero,rzero;wire[3:0]number,rnumber;integer errors=0,samples=0,i;
  RefModule refdut(.clk(clk),.rst_n(rst_n),.mode(mode),.zero(rzero),.number(rnumber));TopModule dut(.*);
  task tick;begin @(posedge clk);#1;samples=samples+1;if({zero,number}!=={rzero,rnumber})errors=errors+1;end endtask
  initial begin rst_n=0;mode=1;#1;samples=samples+1;if({zero,number}!=={rzero,rnumber})errors=errors+1;tick;rst_n=1;
    for(i=0;i<25;i=i+1)tick;mode=0;for(i=0;i<25;i=i+1)tick;
    for(i=0;i<400;i=i+1)begin mode=$urandom;if(i%83==0)rst_n=0;else if(i%83==2)rst_n=1;tick;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
