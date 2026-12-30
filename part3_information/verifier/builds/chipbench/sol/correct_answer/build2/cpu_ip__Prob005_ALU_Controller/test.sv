`timescale 1ns/1ps
module tb;
reg [1:0] ALUOp;
reg [6:0] Funct7;
reg [2:0] Funct3;
wire [3:0] Operation_ref, Operation_dut;
RefModule ref_i(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(Operation_ref));
TopModule dut_i(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(Operation_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (Operation_dut !== Operation_ref) begin errors=errors+1; if (errors<8) $display("Mismatch Operation at %0t: ref=%h dut=%h",$time,Operation_ref,Operation_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
ALUOp=0;
Funct7=0;
Funct3=0;
for(k=0;k<600;k=k+1) begin
ALUOp=k%4;
Funct7=(k%3==0)?7'b0100000:((k%3==1)?0:$urandom);
Funct3=(k/4)%8;
#2; check(); end $finish; end
endmodule
