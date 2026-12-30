`timescale 1ns/1ps
module tb;
reg tb_clk=0; initial forever #5 tb_clk=~tb_clk;
reg [6:0] Opcode;
wire  ALUSrc_ref, ALUSrc_dut;
wire  MemtoReg_ref, MemtoReg_dut;
wire  RegWrite_ref, RegWrite_dut;
wire  MemRead_ref, MemRead_dut;
wire  MemWrite_ref, MemWrite_dut;
wire  Branch_ref, Branch_dut;
wire  JalrSel_ref, JalrSel_dut;
wire [1:0] ALUOp_ref, ALUOp_dut;
wire [1:0] RWSel_ref, RWSel_dut;
RefModule ref_inst(.Opcode(Opcode),.ALUSrc(ALUSrc_ref),.MemtoReg(MemtoReg_ref),.RegWrite(RegWrite_ref),.MemRead(MemRead_ref),.MemWrite(MemWrite_ref),.Branch(Branch_ref),.JalrSel(JalrSel_ref),.ALUOp(ALUOp_ref),.RWSel(RWSel_ref));
TopModule dut_inst(.Opcode(Opcode),.ALUSrc(ALUSrc_dut),.MemtoReg(MemtoReg_dut),.RegWrite(RegWrite_dut),.MemRead(MemRead_dut),.MemWrite(MemWrite_dut),.Branch(Branch_dut),.JalrSel(JalrSel_dut),.ALUOp(ALUOp_dut),.RWSel(RWSel_dut));
integer errors=0,samples=0;
always @(posedge tb_clk or negedge tb_clk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({ALUSrc_ref,MemtoReg_ref,RegWrite_ref,MemRead_ref,MemWrite_ref,Branch_ref,JalrSel_ref,ALUOp_ref,RWSel_ref} !== {ALUSrc_dut,MemtoReg_dut,RegWrite_dut,MemRead_dut,MemWrite_dut,Branch_dut,JalrSel_dut,ALUOp_dut,RWSel_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{ALUSrc_ref,MemtoReg_ref,RegWrite_ref,MemRead_ref,MemWrite_ref,Branch_ref,JalrSel_ref,ALUOp_ref,RWSel_ref},{ALUSrc_dut,MemtoReg_dut,RegWrite_dut,MemRead_dut,MemWrite_dut,Branch_dut,JalrSel_dut,ALUOp_dut,RWSel_dut}); end end
end
integer step;
initial begin
 Opcode=0;
 #17;
 for(step=0;step<1200;step=step+1) begin
 @(negedge tb_clk);
 case(step%9) 0:Opcode=7'b0000011;1:Opcode=7'b0100011;2:Opcode=7'b0010011;3:Opcode=7'b0110011;4:Opcode=7'b1100011;5:Opcode=7'b1101111;6:Opcode=7'b1100111;7:Opcode=7'b0110111;8:Opcode=7'b0010111;endcase
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
