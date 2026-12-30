`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
reg [1:0] d0;
reg [1:0] d1;
reg [1:0] d2;
reg [1:0] d3;
reg [1:0] sel;
wire [1:0] mux_out_ref, mux_out_dut;
RefModule u_ref (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_ref));
TopModule u_dut (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_dut));
task check; begin
samples=samples+1;
if ((mux_out_dut !== mux_out_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
d0=0;
d1=0;
d2=0;
d3=0;
sel=0;
#2;
for(i=0;i<300;i=i+1) begin
#10;
d0=$urandom;
d1=$urandom;
d2=$urandom;
d3=$urandom;
sel=$urandom;
#1; check();
end
#10; $finish;
end
endmodule
