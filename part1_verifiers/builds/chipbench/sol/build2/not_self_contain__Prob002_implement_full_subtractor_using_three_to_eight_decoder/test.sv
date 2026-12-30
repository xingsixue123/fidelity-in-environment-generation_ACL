`timescale 1ns/1ps
module tb;
reg A=0;
reg B=0;
reg Ci=0;
wire D_r,D_c;
wire Co_r,Co_c;
integer errors=0,samples=0;
RefModule r(.A(A),.B(B),.Ci(Ci),.D(D_r),.Co(Co_r));
TopModule dut(.A(A),.B(B),.Ci(Ci),.D(D_c),.Co(Co_c));
task check;begin samples=samples+1;if((D_r !== D_c) || (Co_r !== Co_c)) errors=errors+1;end endtask
reg testing=0;integer i;
initial begin
#2;
testing=1;
for(i=0;i<300;i=i+1) begin
#3;
A=$urandom;
B=$urandom;
Ci=$urandom;
#1;check();
end
#2;
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
