`timescale 1ns/1ps
module tb;
reg [6:0] Opcode;
wire  ALUSrc_ref, ALUSrc_dut;
wire  MemtoReg_ref, MemtoReg_dut;
wire  RegWrite_ref, RegWrite_dut;
wire  MemRead_ref, MemRead_dut;
wire  MemWrite_ref, MemWrite_dut;
wire [1:0] ALUOp_ref, ALUOp_dut;
wire  Branch_ref, Branch_dut;
wire  JalrSel_ref, JalrSel_dut;
wire [1:0] RWSel_ref, RWSel_dut;
RefModule ref_i(.Opcode(Opcode),.ALUSrc(ALUSrc_ref),.MemtoReg(MemtoReg_ref),.RegWrite(RegWrite_ref),.MemRead(MemRead_ref),.MemWrite(MemWrite_ref),.ALUOp(ALUOp_ref),.Branch(Branch_ref),.JalrSel(JalrSel_ref),.RWSel(RWSel_ref));
TopModule dut_i(.Opcode(Opcode),.ALUSrc(ALUSrc_dut),.MemtoReg(MemtoReg_dut),.RegWrite(RegWrite_dut),.MemRead(MemRead_dut),.MemWrite(MemWrite_dut),.ALUOp(ALUOp_dut),.Branch(Branch_dut),.JalrSel(JalrSel_dut),.RWSel(RWSel_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (ALUSrc_dut !== ALUSrc_ref) begin errors=errors+1; if (errors<8) $display("Mismatch ALUSrc at %0t: ref=%h dut=%h",$time,ALUSrc_ref,ALUSrc_dut); end
if ((Opcode==7'h33 || Opcode==7'h13 || Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h67 || Opcode==7'h37 || Opcode==7'h17) && MemtoReg_dut !== MemtoReg_ref) begin errors=errors+1; if (errors<8) $display("Mismatch MemtoReg at %0t: ref=%h dut=%h",$time,MemtoReg_ref,MemtoReg_dut); end
if ((Opcode==7'h33 || Opcode==7'h13 || Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h67 || Opcode==7'h37 || Opcode==7'h17) && RegWrite_dut !== RegWrite_ref) begin errors=errors+1; if (errors<8) $display("Mismatch RegWrite at %0t: ref=%h dut=%h",$time,RegWrite_ref,RegWrite_dut); end
if ((Opcode==7'h33 || Opcode==7'h13 || Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h67 || Opcode==7'h37 || Opcode==7'h17) && MemRead_dut !== MemRead_ref) begin errors=errors+1; if (errors<8) $display("Mismatch MemRead at %0t: ref=%h dut=%h",$time,MemRead_ref,MemRead_dut); end
if ((Opcode==7'h33 || Opcode==7'h13 || Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h67 || Opcode==7'h37 || Opcode==7'h17) && MemWrite_dut !== MemWrite_ref) begin errors=errors+1; if (errors<8) $display("Mismatch MemWrite at %0t: ref=%h dut=%h",$time,MemWrite_ref,MemWrite_dut); end
if ((Opcode==7'h33 || Opcode==7'h13 || Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h67 || Opcode==7'h37 || Opcode==7'h17) && ALUOp_dut !== ALUOp_ref) begin errors=errors+1; if (errors<8) $display("Mismatch ALUOp at %0t: ref=%h dut=%h",$time,ALUOp_ref,ALUOp_dut); end
if ((Opcode==7'h33 || Opcode==7'h13 || Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h67 || Opcode==7'h37 || Opcode==7'h17) && Branch_dut !== Branch_ref) begin errors=errors+1; if (errors<8) $display("Mismatch Branch at %0t: ref=%h dut=%h",$time,Branch_ref,Branch_dut); end
if ((Opcode==7'h33 || Opcode==7'h13 || Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h67 || Opcode==7'h37 || Opcode==7'h17) && JalrSel_dut !== JalrSel_ref) begin errors=errors+1; if (errors<8) $display("Mismatch JalrSel at %0t: ref=%h dut=%h",$time,JalrSel_ref,JalrSel_dut); end
if ((Opcode==7'h33 || Opcode==7'h13 || Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h67 || Opcode==7'h37 || Opcode==7'h17) && RWSel_dut !== RWSel_ref) begin errors=errors+1; if (errors<8) $display("Mismatch RWSel at %0t: ref=%h dut=%h",$time,RWSel_ref,RWSel_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
Opcode=0;
for(k=0;k<600;k=k+1) begin
Opcode=k%128;
#2; check(); end $finish; end
endmodule
