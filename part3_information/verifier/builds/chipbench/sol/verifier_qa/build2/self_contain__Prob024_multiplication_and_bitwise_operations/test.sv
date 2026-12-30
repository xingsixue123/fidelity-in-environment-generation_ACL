`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg [7:0] A;
wire [15:0] B_ref, B_dut;
RefModule good(.A(A),.B(B_ref));
TopModule dut(.A(A),.B(B_dut));
task check; begin samples=samples+1;
for(j=0;j<16;j=j+1) if(B_ref[j]!==1'bx && B_ref[j]!==B_dut[j]) errors=errors+1;
end endtask
initial begin
A=0;
for(i=0;i<500;i=i+1) begin #5;
A=$urandom;
#1;check;
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
