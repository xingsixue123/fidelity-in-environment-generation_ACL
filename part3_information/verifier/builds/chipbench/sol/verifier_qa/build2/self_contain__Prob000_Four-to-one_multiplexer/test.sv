`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg [1:0] d0;
reg [1:0] d1;
reg [1:0] d2;
reg [1:0] d3;
reg [1:0] sel;
wire [1:0] mux_out_ref, mux_out_dut;
RefModule good(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_ref));
TopModule dut(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_dut));
task check; begin samples=samples+1;
for(j=0;j<2;j=j+1) if(mux_out_ref[j]!==1'bx && mux_out_ref[j]!==mux_out_dut[j]) errors=errors+1;
end endtask
initial begin
d0=0;
d1=0;
d2=0;
d3=0;
sel=0;
for(i=0;i<500;i=i+1) begin #5;
d0=$urandom;
d1=$urandom;
d2=$urandom;
d3=$urandom;
sel=$urandom;
#1;check;
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
