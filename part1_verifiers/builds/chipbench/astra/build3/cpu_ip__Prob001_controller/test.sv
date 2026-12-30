`timescale 1ns/1ps
module tb;
reg [6:0] Opcode = '0;
wire ALUSrc_ref, ALUSrc_dut;
wire MemtoReg_ref, MemtoReg_dut;
wire RegWrite_ref, RegWrite_dut;
wire MemRead_ref, MemRead_dut;
wire MemWrite_ref, MemWrite_dut;
wire [1:0] ALUOp_ref, ALUOp_dut;
wire Branch_ref, Branch_dut;
wire JalrSel_ref, JalrSel_dut;
wire [1:0] RWSel_ref, RWSel_dut;
integer errors=0, samples=0;
integer i,j,k,t;
reg checking=0;
reg [31:0] random_state=32'h7139ac4d;
function [31:0] rnd;
 begin
 random_state=random_state^(random_state<<13);
 random_state=random_state^(random_state>>17);
 random_state=random_state^(random_state<<5);
 rnd=random_state;
 end
endfunction
RefModule  ref_model (.Opcode(Opcode), .ALUSrc(ALUSrc_ref), .MemtoReg(MemtoReg_ref), .RegWrite(RegWrite_ref), .MemRead(MemRead_ref), .MemWrite(MemWrite_ref), .ALUOp(ALUOp_ref), .Branch(Branch_ref), .JalrSel(JalrSel_ref), .RWSel(RWSel_ref));
TopModule  dut (.Opcode(Opcode), .ALUSrc(ALUSrc_dut), .MemtoReg(MemtoReg_dut), .RegWrite(RegWrite_dut), .MemRead(MemRead_dut), .MemWrite(MemWrite_dut), .ALUOp(ALUOp_dut), .Branch(Branch_dut), .JalrSel(JalrSel_dut), .RWSel(RWSel_dut));
task check;
 reg bad;
 begin
 if(checking) begin
 bad=0;
 if(ALUSrc_dut !== ALUSrc_ref) bad=1;
case(Opcode)
7'h03,7'h23,7'h13,7'h33,7'h63,7'h67,7'h6f,7'h37,7'h17:
if({MemtoReg_dut,RegWrite_dut,MemRead_dut,MemWrite_dut,ALUOp_dut,Branch_dut,JalrSel_dut,RWSel_dut} !== {MemtoReg_ref,RegWrite_ref,MemRead_ref,MemWrite_ref,ALUOp_ref,Branch_ref,JalrSel_ref,RWSel_ref}) bad=1;
endcase
 samples=samples+1;
 if(bad) begin
 errors=errors+1;
 if(errors<=8) $display("Mismatch at %0t", $time);
 end
 end
 end
endtask



initial begin
 
 checking=1;
 for(i=0;i<128;i=i+1) begin Opcode=i; #2; check; end
repeat(300) begin Opcode=rnd(); #2; check; end
 #2; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
