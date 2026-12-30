`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
reg [7:0] in_A;
reg [7:0] in_B;
reg [1:0] in_operation;
wire [7:0] out_c_ref, out_c_dut;
RefModule u_ref (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_ref));
TopModule u_dut (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_dut));
task check; begin
samples=samples+1;
if ((out_c_dut !== out_c_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
in_A=0;
in_B=0;
in_operation=0;
#2;
for(i=0;i<300;i=i+1) begin
#10;
in_A=$urandom;
in_B=$urandom;
in_operation=$urandom;
#1; check();
end
#10; $finish;
end
endmodule
