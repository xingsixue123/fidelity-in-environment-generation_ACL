`timescale 1ns/1ps
module tb;
reg [31:0] SrcA;
reg [31:0] SrcB;
reg [3:0] Operation;
wire [31:0] ALUResult_ref, ALUResult_dut;
RefModule ref_i(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_ref));
TopModule dut_i(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if ((Operation!=4'd11) && ALUResult_dut !== ALUResult_ref) begin errors=errors+1; if (errors<8) $display("Mismatch ALUResult at %0t: ref=%h dut=%h",$time,ALUResult_ref,ALUResult_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
SrcA=0;
SrcB=0;
Operation=0;
for(k=0;k<600;k=k+1) begin
SrcA=$urandom;
SrcB=$urandom;
Operation=k%16;
#2; check(); end $finish; end
endmodule
