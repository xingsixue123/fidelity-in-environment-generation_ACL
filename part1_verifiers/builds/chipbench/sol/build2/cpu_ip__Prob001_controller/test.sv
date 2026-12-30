`timescale 1ns/1ps
module tb;
reg [6:0] Opcode=0;
wire ALUSrc_r,ALUSrc_c;
wire MemtoReg_r,MemtoReg_c;
wire RegWrite_r,RegWrite_c;
wire MemRead_r,MemRead_c;
wire MemWrite_r,MemWrite_c;
wire [1:0] ALUOp_r,ALUOp_c;
wire Branch_r,Branch_c;
wire JalrSel_r,JalrSel_c;
wire [1:0] RWSel_r,RWSel_c;
integer errors=0,samples=0;
RefModule r(.Opcode(Opcode),.ALUSrc(ALUSrc_r),.MemtoReg(MemtoReg_r),.RegWrite(RegWrite_r),.MemRead(MemRead_r),.MemWrite(MemWrite_r),.ALUOp(ALUOp_r),.Branch(Branch_r),.JalrSel(JalrSel_r),.RWSel(RWSel_r));
TopModule dut(.Opcode(Opcode),.ALUSrc(ALUSrc_c),.MemtoReg(MemtoReg_c),.RegWrite(RegWrite_c),.MemRead(MemRead_c),.MemWrite(MemWrite_c),.ALUOp(ALUOp_c),.Branch(Branch_c),.JalrSel(JalrSel_c),.RWSel(RWSel_c));
task check;begin samples=samples+1;if((ALUSrc_r !== ALUSrc_c) || (MemtoReg_r !== MemtoReg_c) || (RegWrite_r !== RegWrite_c) || (MemRead_r !== MemRead_c) || (MemWrite_r !== MemWrite_c) || (ALUOp_r !== ALUOp_c) || (Branch_r !== Branch_c) || (JalrSel_r !== JalrSel_c) || (RWSel_r !== RWSel_c)) errors=errors+1;end endtask
reg testing=0;integer i;
initial begin
#2;
testing=1;
for(i=0;i<300;i=i+1) begin
#3;
Opcode=$urandom;
Opcode=i%10==0?7'b0000011:i%10==1?7'b0100011:i%10==2?7'b0010011:i%10==3?7'b0110011:i%10==4?7'b1100011:i%10==5?7'b1101111:i%10==6?7'b1100111:i%10==7?7'b0110111:i%10==8?7'b0010111:7'b0000011;
#1;check();
end
#2;
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
