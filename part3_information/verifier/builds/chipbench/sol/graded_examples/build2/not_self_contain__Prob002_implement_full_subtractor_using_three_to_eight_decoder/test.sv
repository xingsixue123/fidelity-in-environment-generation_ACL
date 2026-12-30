`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg A=0;
reg B=0;
reg Ci=0;
wire D_ref, D_dut;
wire Co_ref, Co_dut;
RefModule good(.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
TopModule dut(.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));
task check; begin
samples=samples+1;
if (D_ref !== 1'bx && D_dut !== D_ref) errors=errors+1;
if (Co_ref !== 1'bx && Co_dut !== Co_ref) errors=errors+1;
end endtask
initial begin
#5;
for(step=0;step<64;step=step+1) begin
#3;
A=step[0]; B=step[1]; Ci=step[2];
#1; check();
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
