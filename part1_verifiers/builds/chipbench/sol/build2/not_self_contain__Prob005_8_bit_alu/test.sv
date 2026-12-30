`timescale 1ns/1ps
module tb;
reg [7:0] in_A=0;
reg [7:0] in_B=0;
reg [1:0] in_operation=0;
wire [7:0] out_c_r,out_c_c;
integer errors=0,samples=0;
RefModule r(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c_r));
TopModule dut(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c_c));
task check;begin samples=samples+1;if((out_c_r !== out_c_c)) errors=errors+1;end endtask
reg testing=0;integer i;
initial begin
#2;
testing=1;
for(i=0;i<300;i=i+1) begin
#3;
in_A=$urandom;
in_B=$urandom;
in_operation=$urandom;
#1;check();
end
#2;
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
