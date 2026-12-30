// Reference: combinational branch unit. Cur_PC is zero-extended to 32 bits (not sign-extended, no 9-bit wrap).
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
    wire [31:0] pc32 = {23'd0, Cur_PC};
    wire        branch_sel = Branch & AluResult[0];
    assign PC_Imm  = pc32 + Imm;
    assign PC_Four = pc32 + 32'd4;
    assign BrPC    = JalrSel ? AluResult : (branch_sel ? PC_Imm : 32'd0);
    assign PcSel   = JalrSel | branch_sel;
endmodule
