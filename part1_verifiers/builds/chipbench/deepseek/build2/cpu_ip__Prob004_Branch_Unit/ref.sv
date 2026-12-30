module RefModule (
  input  [8:0]  Cur_PC,
  input  [31:0] Imm,
  input         JalrSel,
  input         Branch,
  input  [31:0] AluResult,
  output [31:0] PC_Imm,
  output [31:0] PC_Four,
  output [31:0] BrPC,
  output        PcSel
);
  wire branch_sel = Branch & AluResult[0];
  assign PC_Imm  = {23'b0, Cur_PC} + Imm;
  assign PC_Four = {23'b0, Cur_PC} + 32'd4;
  assign PcSel   = JalrSel | branch_sel;
  assign BrPC    = JalrSel ? AluResult : (branch_sel ? PC_Imm : 32'd0);
endmodule
