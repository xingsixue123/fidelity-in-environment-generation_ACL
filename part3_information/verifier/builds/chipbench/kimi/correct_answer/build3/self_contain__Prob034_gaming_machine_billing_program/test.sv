`timescale 1ns/1ps
module tb;
  reg clk=0;always #5 clk=~clk;reg rst_n,set,boost;reg[9:0]money;wire[9:0]remain,rremain;wire yellow,red,ryellow,rred;integer errors=0,samples=0,i;
  RefModule refdut(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(rremain),.yellow(ryellow),.red(rred));TopModule dut(.*);
  task tick;begin @(posedge clk);#1;samples=samples+1;if({remain,yellow,red}!=={rremain,ryellow,rred})errors=errors+1;end endtask
  initial begin rst_n=0;set=0;boost=0;money=0;#1;samples=samples+1;if({remain,yellow,red}!=={rremain,ryellow,rred})errors=errors+1;tick;rst_n=1;
    set=1;money=20;tick;set=0;for(i=0;i<25;i=i+1)tick;boost=1;set=1;money=15;tick;set=0;for(i=0;i<12;i=i+1)tick;
    for(i=0;i<500;i=i+1)begin set=$urandom_range(0,4)==0;boost=$urandom;money=$urandom;if(i%113==0)rst_n=0;else if(i%113==2)rst_n=1;tick;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
