`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk; reg [1:0] d0=3,d1=2,d2=1,d3=0,sel=0; wire [1:0] mux_out,rmux_out;
  integer errors=0,samples=0,i;
  RefModule refm(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(rmux_out)); TopModule dut(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out));
  always @(negedge clk) begin samples=samples+1; if(mux_out!==rmux_out) errors=errors+1; end
  initial begin for(i=0;i<64;i=i+1) begin @(posedge clk); sel<=i; d0<=$urandom;d1<=$urandom;d2<=$urandom;d3<=$urandom; end repeat(2) @(posedge clk); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #2000; $display("TIMEOUT"); $finish; end
endmodule
