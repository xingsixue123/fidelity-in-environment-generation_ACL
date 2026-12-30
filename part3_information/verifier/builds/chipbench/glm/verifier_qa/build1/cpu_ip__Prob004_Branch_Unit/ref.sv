module RefModule(
  input [8:0] Cur_PC, input [31:0] Imm, input JalrSel, input Branch,
  input [31:0] AluResult, output logic [31:0] PC_Imm, output logic [31:0] PC_Four,
  output logic [31:0] BrPC, output logic PcSel
);
  wire branch_sel = Branch && AluResult[0];
  always @(*) begin
    PC_Imm = {23'b0,Cur_PC} + Imm;
    PC_Four = {23'b0,Cur_PC} + 32'd4;
    PcSel = JalrSel || branch_sel;
    BrPC = JalrSel ? AluResult : (branch_sel ? PC_Imm : 32'b0);
  end
endmodule
