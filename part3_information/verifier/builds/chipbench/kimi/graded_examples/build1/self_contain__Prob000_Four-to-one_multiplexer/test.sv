`timescale 1ns/1ps
module tb;
 reg [1:0] d0,d1,d2,d3,sel;wire [1:0] mux_out,expected;integer errors=0,samples=0,i;
 RefModule refd(d0,d1,d2,d3,sel,expected);TopModule dut(d0,d1,d2,d3,sel,mux_out);
 initial begin d0=3;d1=2;d2=1;d3=0;for(i=0;i<4;i=i+1)begin sel=i;#1;samples=samples+1;if(mux_out!==expected)errors=errors+1;end
 repeat(300)begin d0=$urandom;d1=$urandom;d2=$urandom;d3=$urandom;sel=$urandom;#1;samples=samples+1;if(mux_out!==expected)errors=errors+1;end $finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
