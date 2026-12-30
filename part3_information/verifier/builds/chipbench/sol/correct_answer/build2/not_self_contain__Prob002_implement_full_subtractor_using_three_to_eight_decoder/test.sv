`timescale 1ns/1ps
module tb;
reg  A;
reg  B;
reg  Ci;
wire  D_ref, D_dut;
wire  Co_ref, Co_dut;
RefModule ref_i(.A(A),.B(B),.Ci(Ci),.D(D_ref),.Co(Co_ref));
TopModule dut_i(.A(A),.B(B),.Ci(Ci),.D(D_dut),.Co(Co_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (D_dut !== D_ref) begin errors=errors+1; if (errors<8) $display("Mismatch D at %0t: ref=%h dut=%h",$time,D_ref,D_dut); end
if (Co_dut !== Co_ref) begin errors=errors+1; if (errors<8) $display("Mismatch Co at %0t: ref=%h dut=%h",$time,Co_ref,Co_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
A=0;
B=0;
Ci=0;
for(k=0;k<600;k=k+1) begin
A=(k/1)%2;
B=(k/2)%2;
Ci=(k/4)%2;
#2; check(); end $finish; end
endmodule
