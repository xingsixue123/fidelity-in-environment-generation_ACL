module RefModule(
    input  logic [8:0] Cur_PC,
    input  logic [31:0] Imm,
    input  logic       JalrSel,
    input  logic       Branch,
    input  logic [31:0] AluResult,
    output logic [31:0] PC_Imm,
    output logic [31:0] PC_Four,
    output logic [31:0] BrPC,
    output logic       PcSel
);
    logic [31:0] cur_pc_ext = {23'b0, Cur_PC};
    assign PC_Imm = cur_pc_ext + Imm;
    assign PC_Four = cur_pc_ext + 32'd4;
    assign PcSel = JalrSel || (Branch && AluResult[0]);
    assign BrPC = JalrSel ? AluResult : ((Branch && AluResult[0]) ? PC_Imm : 32'd0);
endmodule
