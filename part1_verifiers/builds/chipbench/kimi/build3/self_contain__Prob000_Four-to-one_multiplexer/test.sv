`timescale 1ps/1ps
module tb;
  logic [1:0] d0,d1,d2,d3,sel;wire [1:0] mux_out,rmux_out;integer errors=0,samples=0,k;
  RefModule refm(d0,d1,d2,d3,sel,mux_out);TopModule dut(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(rmux_out));
  initial for(k=0;k<1000;k=k+1)begin d0=$urandom;d1=$urandom;d2=$urandom;d3=$urandom;sel=k;#1;samples=samples+1;if(mux_out!==rmux_out)errors=errors+1;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
