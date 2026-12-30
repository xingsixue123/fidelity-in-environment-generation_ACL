`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg [3:0] A_in=0;
reg [3:0] B_in=0;
reg C_1=0;
wire [3:0] S_ref, S_dut;
wire CO_ref, CO_dut;
RefModule good(.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
TopModule dut(.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));
task check; begin
samples=samples+1;
for(integer bitidx=0; bitidx<4; bitidx=bitidx+1) if (S_ref[bitidx] !== 1'bx && S_dut[bitidx] !== S_ref[bitidx]) errors=errors+1;
if (CO_ref !== 1'bx && CO_dut !== CO_ref) errors=errors+1;
end endtask
initial begin
#5;
for(step=0;step<512;step=step+1) begin
#3;
A_in = step[3:0]; B_in = step[7:4]; C_1 = step[8];
#1; check();
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
