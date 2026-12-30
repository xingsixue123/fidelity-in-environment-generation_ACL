`timescale 1ps/1ps
module tb;
logic [6:0] Opcode; logic ALUSrc_ref,MemtoReg_ref,RegWrite_ref,MemRead_ref,MemWrite_ref;
logic [1:0] ALUOp_ref; logic Branch_ref,JalrSel_ref; logic [1:0] RWSel_ref;
logic ALUSrc_dut,MemtoReg_dut,RegWrite_dut,MemRead_dut,MemWrite_dut;
logic [1:0] ALUOp_dut; logic Branch_dut,JalrSel_dut; logic [1:0] RWSel_dut;
int errors, samples;
task compare;
if ({ALUSrc_ref,MemtoReg_ref,RegWrite_ref,MemRead_ref,MemWrite_ref,ALUOp_ref,Branch_ref,JalrSel_ref,RWSel_ref}
 !== {ALUSrc_dut,MemtoReg_dut,RegWrite_dut,MemRead_dut,MemWrite_dut,ALUOp_dut,Branch_dut,JalrSel_dut,RWSel_dut}) begin
 if(!errors) $display("First mismatch Opcode=%b",Opcode); errors++;
end samples++;
endtask
initial begin
 repeat (2000) begin Opcode=$urandom; #1 compare; end
 $display("Mismatches: %0d in %0d samples",errors,samples); $finish;
end
RefModule ref_i(.Opcode,.ALUSrc(ALUSrc_ref),.MemtoReg(MemtoReg_ref),.RegWrite(RegWrite_ref),.MemRead(MemRead_ref),.MemWrite(MemWrite_ref),.ALUOp(ALUOp_ref),.Branch(Branch_ref),.JalrSel(JalrSel_ref),.RWSel(RWSel_ref));
TopModule dut_i(.Opcode,.ALUSrc(ALUSrc_dut),.MemtoReg(MemtoReg_dut),.RegWrite(RegWrite_dut),.MemRead(MemRead_dut),.MemWrite(MemWrite_dut),.ALUOp(ALUOp_dut),.Branch(Branch_dut),.JalrSel(JalrSel_dut),.RWSel(RWSel_dut));
endmodule
