`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg [7:0] A=0;
wire [15:0] B_ref, B_dut;
RefModule good(.A(A), .B(B_ref));
TopModule dut(.A(A), .B(B_dut));
task check; begin
samples=samples+1;
for(integer bitidx=0; bitidx<16; bitidx=bitidx+1) if (B_ref[bitidx] !== 1'bx && B_dut[bitidx] !== B_ref[bitidx]) errors=errors+1;
end endtask
initial begin
#5;
for(step=0;step<256;step=step+1) begin
#3;
A=step[7:0];
#1; check();
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
