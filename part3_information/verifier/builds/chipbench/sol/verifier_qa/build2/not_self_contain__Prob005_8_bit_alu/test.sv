`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg [7:0] in_A;
reg [7:0] in_B;
reg [1:0] in_operation;
wire [7:0] out_c_ref, out_c_dut;
RefModule good(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c_ref));
TopModule dut(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c_dut));
task check; begin samples=samples+1;
for(j=0;j<8;j=j+1) if(out_c_ref[j]!==1'bx && out_c_ref[j]!==out_c_dut[j]) errors=errors+1;
end endtask
initial begin
in_A=0;
in_B=0;
in_operation=0;
for(i=0;i<500;i=i+1) begin #5;
in_A=$urandom;
in_B=$urandom;
in_operation=$urandom;
#1;check;
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
