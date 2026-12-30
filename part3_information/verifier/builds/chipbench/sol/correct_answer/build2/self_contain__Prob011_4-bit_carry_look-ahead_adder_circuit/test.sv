`timescale 1ns/1ps
module tb;
reg [3:0] A_in;
reg [3:0] B_in;
reg  C_1;
wire [3:0] S_ref, S_dut;
wire  CO_ref, CO_dut;
RefModule ref_i(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_ref),.CO(CO_ref));
TopModule dut_i(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_dut),.CO(CO_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (S_dut !== S_ref) begin errors=errors+1; if (errors<8) $display("Mismatch S at %0t: ref=%h dut=%h",$time,S_ref,S_dut); end
if (CO_dut !== CO_ref) begin errors=errors+1; if (errors<8) $display("Mismatch CO at %0t: ref=%h dut=%h",$time,CO_ref,CO_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
A_in=0;
B_in=0;
C_1=0;
for(k=0;k<600;k=k+1) begin
A_in=k%16;
B_in=(k/16)%16;
C_1=$urandom;
#2; check(); end $finish; end
endmodule
