`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
reg [7:0] A;
wire [15:0] B_ref, B_dut;
RefModule u_ref (.A(A), .B(B_ref));
TopModule u_dut (.A(A), .B(B_dut));
task check; begin
samples=samples+1;
if ((B_dut !== B_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
A=0;
#2;
for(i=0;i<300;i=i+1) begin
#10;
A=$urandom;
#1; check();
end
#10; $finish;
end
endmodule
