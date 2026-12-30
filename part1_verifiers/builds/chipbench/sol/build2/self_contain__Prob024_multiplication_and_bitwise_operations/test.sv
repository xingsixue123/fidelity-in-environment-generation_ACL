`timescale 1ns/1ps
module tb;
reg [7:0] A=0;
wire [15:0] B_r,B_c;
integer errors=0,samples=0;
RefModule r(.A(A),.B(B_r));
TopModule dut(.A(A),.B(B_c));
task check;begin samples=samples+1;if((B_r !== B_c)) errors=errors+1;end endtask
reg testing=0;integer i;
initial begin
#2;
testing=1;
for(i=0;i<300;i=i+1) begin
#3;
A=$urandom;
#1;check();
end
#2;
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
