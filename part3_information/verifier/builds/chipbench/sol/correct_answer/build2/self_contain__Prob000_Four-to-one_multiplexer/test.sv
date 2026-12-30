`timescale 1ns/1ps
module tb;
reg [1:0] d0;
reg [1:0] d1;
reg [1:0] d2;
reg [1:0] d3;
reg [1:0] sel;
wire [1:0] mux_out_ref, mux_out_dut;
RefModule ref_i(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_ref));
TopModule dut_i(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (mux_out_dut !== mux_out_ref) begin errors=errors+1; if (errors<8) $display("Mismatch mux_out at %0t: ref=%h dut=%h",$time,mux_out_ref,mux_out_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
d0=0;
d1=0;
d2=0;
d3=0;
sel=0;
for(k=0;k<600;k=k+1) begin
d0=$urandom;
d1=((k%7)==1);
d2=((k%7)==2);
d3=$urandom;
sel=(k/11)%2;
#2; check(); end $finish; end
endmodule
