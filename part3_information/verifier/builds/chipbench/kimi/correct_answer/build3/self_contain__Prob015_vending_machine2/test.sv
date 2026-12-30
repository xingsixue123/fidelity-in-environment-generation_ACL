`timescale 1ns/1ps
module tb;
  reg clk=0;always #5 clk=~clk;reg rst,d1,d2,sel;wire out1,out2,out3,rout1,rout2,rout3;integer errors=0,samples=0,i;
  RefModule refdut(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(rout1),.out2(rout2),.out3(rout3));TopModule dut(.*);
  task check;begin #1;samples=samples+1;if({out1,out2,out3}!=={rout1,rout2,rout3})errors=errors+1;end endtask
  task tick;begin @(posedge clk);#1;samples=samples+1;if({out1,out2,out3}!=={rout1,rout2,rout3})errors=errors+1;end endtask
  initial begin rst=0;d1=0;d2=0;sel=0;check;tick;rst=1;
    d1=1;tick;tick;tick;sel=1;check;tick;d1=0;d2=1;tick;tick;tick;sel=0;check;tick;
    d1=1;d2=1;tick;d1=0;d2=0;tick;
    for(i=0;i<500;i=i+1)begin d1=$urandom;d2=$urandom;sel=$urandom;if(i%79==0)rst=0;else if(i%79==2)rst=1;tick;if(i%11==0)begin sel=~sel;check;end end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
