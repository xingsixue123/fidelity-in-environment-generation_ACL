`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg A;
reg B;
reg Ci;
wire D_ref, D_dut;
wire Co_ref, Co_dut;
RefModule good(.A(A),.B(B),.Ci(Ci),.D(D_ref),.Co(Co_ref));
TopModule dut(.A(A),.B(B),.Ci(Ci),.D(D_dut),.Co(Co_dut));
task check; begin samples=samples+1;
if (D_ref!==1'bx && D_ref !== D_dut) errors=errors+1;
if (Co_ref!==1'bx && Co_ref !== Co_dut) errors=errors+1;
end endtask
initial begin
A=0;
B=0;
Ci=0;
for(i=0;i<500;i=i+1) begin #5;
A=i<8?(i>>2)&1:($urandom%2);
B=i<8?(i>>1)&1:($urandom%2);
Ci=i<8?i&1:($urandom%2);
#1;check;
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
