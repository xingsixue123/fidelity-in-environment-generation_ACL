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
    wire Branch_Sel = Branch && AluResult[0];

    assign PC_Imm  = {23'd0, Cur_PC} + Imm;
    assign PC_Four = {23'd0, Cur_PC} + 32'd4;
    assign BrPC    = JalrSel ? AluResult : (Branch_Sel ? PC_Imm : 32'd0);
    assign PcSel   = JalrSel || Branch_Sel;
endmodule
