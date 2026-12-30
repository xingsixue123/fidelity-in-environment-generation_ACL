module RefModule(Cur_PC,Imm,JalrSel,Branch,AluResult,PC_Imm,PC_Four,BrPC,PcSel);
input [8:0] Cur_PC;input [31:0] Imm;input JalrSel;input Branch;input [31:0] AluResult;
output [31:0] PC_Imm;output [31:0] PC_Four;output [31:0] BrPC;output PcSel;
assign PC_Imm={23'b0,Cur_PC}+Imm; assign PC_Four={23'b0,Cur_PC}+32'd4; assign PcSel=JalrSel || (Branch && AluResult[0]); assign BrPC=JalrSel?AluResult:(Branch&&AluResult[0]?PC_Imm:32'b0);
endmodule
