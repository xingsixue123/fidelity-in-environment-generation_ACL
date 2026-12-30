`timescale 1ns/1ps
module tb;
reg [3:0] A_in=0;
reg [3:0] B_in=0;
reg C_1=0;
wire [3:0] S_r,S_c;
wire CO_r,CO_c;
integer errors=0,samples=0;
RefModule r(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_r),.CO(CO_r));
TopModule dut(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_c),.CO(CO_c));
task check;begin samples=samples+1;if((S_r !== S_c) || (CO_r !== CO_c)) errors=errors+1;end endtask
reg testing=0;integer i;
initial begin
#2;
testing=1;
for(i=0;i<300;i=i+1) begin
#3;
A_in=$urandom;
B_in=$urandom;
C_1=$urandom;
#1;check();
end
#2;
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
