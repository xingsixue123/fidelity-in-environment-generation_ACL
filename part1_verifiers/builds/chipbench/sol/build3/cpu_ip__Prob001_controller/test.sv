`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg [6:0] Opcode=0;
wire ALUSrc_r,ALUSrc_d;
wire MemtoReg_r,MemtoReg_d;
wire RegWrite_r,RegWrite_d;
wire MemRead_r,MemRead_d;
wire MemWrite_r,MemWrite_d;
wire [1:0] ALUOp_r,ALUOp_d;
wire Branch_r,Branch_d;
wire JalrSel_r,JalrSel_d;
wire [1:0] RWSel_r,RWSel_d;
RefModule ref_inst(.Opcode(Opcode),.ALUSrc(ALUSrc_r),.MemtoReg(MemtoReg_r),.RegWrite(RegWrite_r),.MemRead(MemRead_r),.MemWrite(MemWrite_r),.ALUOp(ALUOp_r),.Branch(Branch_r),.JalrSel(JalrSel_r),.RWSel(RWSel_r));
TopModule dut_inst(.Opcode(Opcode),.ALUSrc(ALUSrc_d),.MemtoReg(MemtoReg_d),.RegWrite(RegWrite_d),.MemRead(MemRead_d),.MemWrite(MemWrite_d),.ALUOp(ALUOp_d),.Branch(Branch_d),.JalrSel(JalrSel_d),.RWSel(RWSel_d));
task check; begin samples=samples+1; if((ALUSrc_r !== ALUSrc_d) || (MemtoReg_r !== MemtoReg_d) || (RegWrite_r !== RegWrite_d) || (MemRead_r !== MemRead_d) || (MemWrite_r !== MemWrite_d) || (ALUOp_r !== ALUOp_d) || (Branch_r !== Branch_d) || (JalrSel_r !== JalrSel_d) || (RWSel_r !== RWSel_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "cpu_ip__Prob001_controller",$time);end end endtask
integer k; initial begin
Opcode=0;
for(k=0;k<300;k=k+1) begin #5;
Opcode=(k<128?k:$random);
#2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
