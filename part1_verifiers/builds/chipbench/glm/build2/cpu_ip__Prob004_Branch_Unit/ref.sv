module RefModule(
    input [8:0] Cur_PC,
    input [31:0] Imm,
    input JalrSel,
    input Branch,
    input [31:0] AluResult,
    output logic [31:0] PC_Imm,
    output logic [31:0] PC_Four,
    output logic [31:0] BrPC,
    output logic PcSel
);
    wire [31:0] pc32 = {23'b0, Cur_PC};
    wire branch_sel = Branch & AluResult[0];
    assign PC_Imm = pc32 + Imm;
    assign PC_Four = pc32 + 32'd4;
    always_comb begin
        if (JalrSel) BrPC = AluResult;
        else if (branch_sel) BrPC = PC_Imm;
        else BrPC = 32'd0;
    end
    assign PcSel = JalrSel || branch_sel;
endmodule
