`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg [3:0] A_in;
reg [3:0] B_in;
reg C_1;
wire [3:0] S_ref, S_dut;
wire CO_ref, CO_dut;
RefModule good(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_ref),.CO(CO_ref));
TopModule dut(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_dut),.CO(CO_dut));
task check; begin samples=samples+1;
for(j=0;j<4;j=j+1) if(S_ref[j]!==1'bx && S_ref[j]!==S_dut[j]) errors=errors+1;
if (CO_ref!==1'bx && CO_ref !== CO_dut) errors=errors+1;
end endtask
initial begin
A_in=0;
B_in=0;
C_1=0;
for(i=0;i<512;i=i+1) begin #5;
A_in=i%16;
B_in=(i/16)%16;
C_1=(i/256)%2;
#1;check;
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
