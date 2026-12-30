module RefModule (
  input  [8:0]  Cur_PC,
  input  [31:0] Imm,
  input  JalrSel, Branch,
  input  [31:0] AluResult,
  output [31:0] PC_Imm, PC_Four, BrPC,
  output PcSel
);
  wire [31:0] pc32 = {23'd0, Cur_PC};
  wire bsel = Branch && AluResult[0];
  assign PC_Imm  = pc32 + Imm;
  assign PC_Four = pc32 + 32'd4;
  assign BrPC = JalrSel ? AluResult : (bsel ? PC_Imm : 32'd0);
  assign PcSel = JalrSel || bsel;
endmodule
