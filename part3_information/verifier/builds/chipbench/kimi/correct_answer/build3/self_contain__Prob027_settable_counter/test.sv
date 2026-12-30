`timescale 1ns/1ps
module tb;
  reg clk=0;always #5 clk=~clk;reg rst_n,set;reg[3:0]set_num;wire zero,rzero;wire[3:0]number,rnumber;integer errors=0,samples=0,i;
  RefModule refdut(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(rzero),.number(rnumber));TopModule dut(.*);
  task tick;begin @(posedge clk);#1;samples=samples+1;if({zero,number}!=={rzero,rnumber})errors=errors+1;end endtask
  initial begin rst_n=0;set=0;set_num=0;#1;samples=samples+1;if({zero,number}!=={rzero,rnumber})errors=errors+1;tick;rst_n=1;
    for(i=0;i<20;i=i+1)tick;set=1;set_num=4'hf;tick;tick;set=0;for(i=0;i<4;i=i+1)tick;set=1;set_num=0;tick;tick;set=0;
    for(i=0;i<400;i=i+1)begin set=$urandom;set_num=$urandom;if(i%73==0)rst_n=0;else if(i%73==2)rst_n=1;tick;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
