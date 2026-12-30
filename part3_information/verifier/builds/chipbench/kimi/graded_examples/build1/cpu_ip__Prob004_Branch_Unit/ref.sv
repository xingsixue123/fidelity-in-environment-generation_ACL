module RefModule(input [8:0] Cur_PC,input [31:0] Imm,input JalrSel,Branch,input [31:0] AluResult,
 output [31:0] PC_Imm,PC_Four,output reg [31:0] BrPC,output PcSel);
 wire branch_sel=Branch&&AluResult[0];
 assign PC_Imm={23'd0,Cur_PC}+Imm;
 assign PC_Four={23'd0,Cur_PC}+32'd4;
 assign PcSel=JalrSel||branch_sel;
 always @* begin
  if(JalrSel) BrPC=AluResult;
  else if(branch_sel) BrPC=PC_Imm;
  else BrPC=0;
 end
endmodule
