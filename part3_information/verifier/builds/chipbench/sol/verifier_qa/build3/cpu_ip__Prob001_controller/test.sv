`timescale 1ns/1ps
module tb;
logic [6:0] Opcode;
logic ALUSrc_ref;
logic MemtoReg_ref;
logic RegWrite_ref;
logic MemRead_ref;
logic MemWrite_ref;
logic [1:0] ALUOp_ref;
logic Branch_ref;
logic JalrSel_ref;
logic [1:0] RWSel_ref;
logic ALUSrc_dut;
logic MemtoReg_dut;
logic RegWrite_dut;
logic MemRead_dut;
logic MemWrite_dut;
logic [1:0] ALUOp_dut;
logic Branch_dut;
logic JalrSel_dut;
logic [1:0] RWSel_dut;
logic tick=0; always #5 tick=~tick;
RefModule good(.Opcode(Opcode),.ALUSrc(ALUSrc_ref),.MemtoReg(MemtoReg_ref),.RegWrite(RegWrite_ref),.MemRead(MemRead_ref),.MemWrite(MemWrite_ref),.ALUOp(ALUOp_ref),.Branch(Branch_ref),.JalrSel(JalrSel_ref),.RWSel(RWSel_ref));
TopModule dut(.Opcode(Opcode),.ALUSrc(ALUSrc_dut),.MemtoReg(MemtoReg_dut),.RegWrite(RegWrite_dut),.MemRead(MemRead_dut),.MemWrite(MemWrite_dut),.ALUOp(ALUOp_dut),.Branch(Branch_dut),.JalrSel(JalrSel_dut),.RWSel(RWSel_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; if(ALUSrc_ref !== 1'bx && ALUSrc_ref !== ALUSrc_dut) bad=1;
if(MemtoReg_ref !== 1'bx && MemtoReg_ref !== MemtoReg_dut) bad=1;
if(RegWrite_ref !== 1'bx && RegWrite_ref !== RegWrite_dut) bad=1;
if(MemRead_ref !== 1'bx && MemRead_ref !== MemRead_dut) bad=1;
if(MemWrite_ref !== 1'bx && MemWrite_ref !== MemWrite_dut) bad=1;
for(int k=0;k<2;k=k+1) if(ALUOp_ref[k] !== 1'bx && ALUOp_ref[k] !== ALUOp_dut[k]) bad=1;
if(Branch_ref !== 1'bx && Branch_ref !== Branch_dut) bad=1;
if(JalrSel_ref !== 1'bx && JalrSel_ref !== JalrSel_dut) bad=1;
for(int k=0;k<2;k=k+1) if(RWSel_ref[k] !== 1'bx && RWSel_ref[k] !== RWSel_dut[k]) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge tick or negedge tick) begin #1; sample(); end
initial begin

Opcode=0;
for(integer i=0;i<300;i=i+1) begin
  @(negedge tick);
  Opcode=$urandom;
  
  
if(i<9) case(i) 0:Opcode=7'b0000011;1:Opcode=7'b0100011;2:Opcode=7'b0110011;3:Opcode=7'b0010011;4:Opcode=7'b1100011;5:Opcode=7'b1101111;6:Opcode=7'b1100111;7:Opcode=7'b0110111;8:Opcode=7'b0010111;endcase
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
