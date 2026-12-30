`timescale 1ns/1ps
module tb;
  reg clk=0;always #5 clk=~clk;reg rst_n;reg[1:0]wave_choice;wire[4:0]wave,rwave;integer errors=0,samples=0,i,j;
  RefModule refdut(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(rwave));TopModule dut(.*);
  task tick;begin @(posedge clk);#1;samples=samples+1;if(wave!==rwave)errors=errors+1;end endtask
  initial begin rst_n=0;wave_choice=0;#1;samples=samples+1;if(wave!==rwave)errors=errors+1;tick;rst_n=1;
    for(j=0;j<4;j=j+1)begin wave_choice=j;for(i=0;i<100;i=i+1)tick;end
    for(i=0;i<500;i=i+1)begin wave_choice=$urandom;if(i%131==0)rst_n=0;else if(i%131==2)rst_n=1;tick;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
