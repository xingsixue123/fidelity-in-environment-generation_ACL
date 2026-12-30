`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg [1:0] d0;
reg [1:0] d1;
reg [1:0] d2;
reg [1:0] d3;
reg [1:0] sel;
wire [1:0] mux_out_ref, mux_out_dut;
RefModule u_ref(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_ref));
TopModule u_dut(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) for(j=0;j<2;j=j+1) if(mux_out_ref[j] !== 1'bx && mux_out_ref[j] !== mux_out_dut[j]) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task probe; begin #1;check;end endtask
initial begin
d0=0;
d1=0;
d2=0;
d3=0;
sel=0;
probe;
#1;check;
repeat(400) begin
d0=$urandom;
d1=$urandom;
d2=$urandom;
d3=$urandom;
sel=$urandom;
probe;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
