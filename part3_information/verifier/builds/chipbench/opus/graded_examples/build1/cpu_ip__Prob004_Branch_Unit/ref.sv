module RefModule (
    input  logic [8:0]  Cur_PC,
    input  logic [31:0] Imm,
    input  logic        JalrSel,
    input  logic        Branch,
    input  logic [31:0] AluResult,
    output logic [31:0] PC_Imm,
    output logic [31:0] PC_Four,
    output logic [31:0] BrPC,
    output logic        PcSel
);
    logic [31:0] pc_ext;
    logic        branch_sel;

    assign pc_ext     = {23'd0, Cur_PC};          // zero-extended PC
    assign PC_Imm     = pc_ext + Imm;             // 32-bit addition (wraps)
    assign PC_Four    = pc_ext + 32'd4;
    assign branch_sel = Branch && AluResult[0];
    assign BrPC       = JalrSel ? AluResult : (branch_sel ? PC_Imm : 32'd0);
    assign PcSel      = JalrSel || branch_sel;
endmodule
