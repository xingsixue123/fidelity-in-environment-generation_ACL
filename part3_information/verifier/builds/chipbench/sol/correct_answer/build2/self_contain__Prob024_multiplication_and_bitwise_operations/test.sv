`timescale 1ns/1ps
module tb;
reg [7:0] A;
wire [15:0] B_ref, B_dut;
RefModule ref_i(.A(A),.B(B_ref));
TopModule dut_i(.A(A),.B(B_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (B_dut !== B_ref) begin errors=errors+1; if (errors<8) $display("Mismatch B at %0t: ref=%h dut=%h",$time,B_ref,B_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
A=0;
for(k=0;k<600;k=k+1) begin
A=$urandom;
#2; check(); end $finish; end
endmodule
