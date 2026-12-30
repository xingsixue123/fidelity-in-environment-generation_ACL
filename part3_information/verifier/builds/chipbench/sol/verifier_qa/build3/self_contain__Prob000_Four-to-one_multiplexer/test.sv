`timescale 1ns/1ps
module tb;
logic [1:0] d0;
logic [1:0] d1;
logic [1:0] d2;
logic [1:0] d3;
logic [1:0] sel;
logic [1:0] mux_out_ref;
logic [1:0] mux_out_dut;
logic tick=0; always #5 tick=~tick;
RefModule good(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_ref));
TopModule dut(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; for(int k=0;k<2;k=k+1) if(mux_out_ref[k] !== 1'bx && mux_out_ref[k] !== mux_out_dut[k]) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge tick or negedge tick) begin #1; sample(); end
initial begin

d0=0; d1=0; d2=0; d3=0; sel=0;
for(integer i=0;i<100;i=i+1) begin
  @(negedge tick);
  d0=$urandom;
d1=$urandom;
d2=$urandom;
d3=$urandom;
sel=$urandom;
  
  
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
