`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
reg A;
reg B;
reg Ci;
wire D_ref, D_dut;
wire Co_ref, Co_dut;
RefModule u_ref (.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
TopModule u_dut (.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));
task check; begin
samples=samples+1;
if ((D_dut !== D_ref) || (Co_dut !== Co_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
A=0;
B=0;
Ci=0;
#2;
for(i=0;i<300;i=i+1) begin
#10;
A=(i%13==0 || i%17==0 || ($urandom%4==0));
B=(i%13==0 || i%17==0 || ($urandom%4==0));
Ci=(i%13==0 || i%17==0 || ($urandom%4==0));
#1; check();
end
#10; $finish;
end
endmodule
