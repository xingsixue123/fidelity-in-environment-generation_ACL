`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg [1:0] d0,d1,d2,d3,sel; wire [1:0] mux_out,rmux_out; integer errors=0,samples=0,i,j;
  RefModule refdut(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(rmux_out)); TopModule dut(.*);
  task check;begin #1;samples=samples+1;if(mux_out !== rmux_out)errors=errors+1;end endtask
  initial begin for(i=0;i<4;i=i+1)begin sel=i;d0=0;d1=1;d2=2;d3=3;check;d0=3;d1=2;d2=1;d3=0;check;end for(j=0;j<500;j=j+1)begin d0=$urandom;d1=$urandom;d2=$urandom;d3=$urandom;sel=$urandom;check;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
