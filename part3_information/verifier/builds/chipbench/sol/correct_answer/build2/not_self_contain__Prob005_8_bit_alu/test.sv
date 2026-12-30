`timescale 1ns/1ps
module tb;
reg [7:0] in_A;
reg [7:0] in_B;
reg [1:0] in_operation;
wire [7:0] out_c_ref, out_c_dut;
RefModule ref_i(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c_ref));
TopModule dut_i(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (out_c_dut !== out_c_ref) begin errors=errors+1; if (errors<8) $display("Mismatch out_c at %0t: ref=%h dut=%h",$time,out_c_ref,out_c_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
in_A=0;
in_B=0;
in_operation=0;
for(k=0;k<600;k=k+1) begin
in_A=$urandom;
in_B=$urandom;
in_operation=$urandom;
#2; check(); end $finish; end
endmodule
