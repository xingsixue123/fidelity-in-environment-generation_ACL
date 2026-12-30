`timescale 1ns/1ps
module tb;
  reg clk=0;always #5 clk=~clk;reg rst_n,pass_request;wire[7:0]clock,rclock;wire red,yellow,green,rred,ryellow,rgreen;integer errors=0,samples=0,i;
  RefModule refdut(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(rclock),.red(rred),.yellow(ryellow),.green(rgreen));TopModule dut(.*);
  task tick;begin @(posedge clk);#1;samples=samples+1;if({clock,red,yellow,green}!=={rclock,rred,ryellow,rgreen})errors=errors+1;end endtask
  initial begin rst_n=0;pass_request=0;#1;samples=samples+1;if({clock,red,yellow,green}!=={rclock,rred,ryellow,rgreen})errors=errors+1;tick;rst_n=1;
    for(i=0;i<200;i=i+1)begin pass_request=(i==50||i==75);tick;end
    for(i=0;i<1000;i=i+1)begin pass_request=$urandom;if(i%313==0)rst_n=0;else if(i%313==2)rst_n=1;tick;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
