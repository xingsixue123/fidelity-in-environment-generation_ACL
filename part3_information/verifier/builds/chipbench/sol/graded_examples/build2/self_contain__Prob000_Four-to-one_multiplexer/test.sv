`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg [1:0] d0=0;
reg [1:0] d1=0;
reg [1:0] d2=0;
reg [1:0] d3=0;
reg [1:0] sel=0;
wire [1:0] mux_out_ref, mux_out_dut;
RefModule good(.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_ref));
TopModule dut(.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_dut));
task check; begin
samples=samples+1;
for(integer bitidx=0; bitidx<2; bitidx=bitidx+1) if (mux_out_ref[bitidx] !== 1'bx && mux_out_dut[bitidx] !== mux_out_ref[bitidx]) errors=errors+1;
end endtask
initial begin
#5;
for(step=0;step<250;step=step+1) begin
#3;
sel = step[1:0]; d0=$urandom; d1=$urandom; d2=$urandom; d3=$urandom;
#1; check();
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
