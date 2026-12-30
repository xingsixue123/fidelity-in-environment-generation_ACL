`default_nettype wire

module RefModule (
    input        [8:0]  Cur_PC,
    input        [31:0] Imm,
    input               JalrSel,
    input               Branch,
    input        [31:0] AluResult,
    output logic [31:0] PC_Imm,
    output logic [31:0] PC_Four,
    output logic [31:0] BrPC,
    output logic        PcSel
);
    logic Branch_Sel;
    assign PC_Imm     = {23'b0, Cur_PC} + Imm;
    assign PC_Four    = {23'b0, Cur_PC} + 32'd4;
    assign Branch_Sel = Branch && AluResult[0];
    assign BrPC       = JalrSel ? AluResult : (Branch_Sel ? PC_Imm : 32'd0);
    assign PcSel      = JalrSel || Branch_Sel;
endmodule
