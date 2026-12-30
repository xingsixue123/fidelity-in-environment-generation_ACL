`timescale 1ns/1ps
module tb;
  reg clk=0;always #5 clk=~clk;reg rst,data;wire flag,rflag;integer errors=0,samples=0,i;
  RefModule refdut(.clk(clk),.rst(rst),.data(data),.flag(rflag));TopModule dut(.*);
  task tick;begin @(posedge clk);#1;samples=samples+1;if(flag!==rflag)errors=errors+1;end endtask
  initial begin rst=0;data=0;#1;samples=samples+1;if(flag!==rflag)errors=errors+1;tick;rst=1;
    data=1;for(i=0;i<5;i=i+1)tick;data=0;tick;data=1;for(i=0;i<4;i=i+1)tick;
    for(i=0;i<400;i=i+1)begin data=$urandom;if(i%67==0)rst=0;else if(i%67==2)rst=1;tick;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
