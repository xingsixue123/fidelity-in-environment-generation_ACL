`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
reg [3:0] A_in;
reg [3:0] B_in;
reg C_1;
wire [3:0] S_ref, S_dut;
wire CO_ref, CO_dut;
RefModule u_ref (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
TopModule u_dut (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));
task check; begin
samples=samples+1;
if ((S_dut !== S_ref) || (CO_dut !== CO_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
A_in=0;
B_in=0;
C_1=0;
#2;
for(i=0;i<300;i=i+1) begin
#10;
A_in=$urandom;
B_in=$urandom;
C_1=(i%13==0 || i%17==0 || ($urandom%4==0));
#1; check();
end
#10; $finish;
end
endmodule
