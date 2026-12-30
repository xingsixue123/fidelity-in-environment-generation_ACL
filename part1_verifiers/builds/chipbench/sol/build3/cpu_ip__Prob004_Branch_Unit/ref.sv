module RefModule(Cur_PC,Imm,JalrSel,Branch,AluResult,PC_Imm,PC_Four,BrPC,PcSel);
input wire [8:0] Cur_PC;
input wire [31:0] Imm;
input wire JalrSel;
input wire Branch;
input wire [31:0] AluResult;
output wire [31:0] PC_Imm;
output wire [31:0] PC_Four;
output wire [31:0] BrPC;
output wire PcSel;
assign PC_Imm={23'b0,Cur_PC}+Imm;assign PC_Four={23'b0,Cur_PC}+32'd4;assign PcSel=JalrSel||(Branch&&AluResult[0]);assign BrPC=JalrSel?AluResult:(Branch&&AluResult[0]?PC_Imm:0);
endmodule
