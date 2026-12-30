`timescale 1 ps/1 ps
// Reference: combinational branch unit.
module RefModule (
    input  wire [8:0]  Cur_PC,
    input  wire [31:0] Imm,
    input  wire        JalrSel,
    input  wire        Branch,
    input  wire [31:0] AluResult,
    output logic [31:0] PC_Imm,
    output logic [31:0] PC_Four,
    output logic [31:0] BrPC,
    output logic        PcSel
);
    logic Branch_Sel;
    always @* begin
        PC_Imm     = {23'd0, Cur_PC} + Imm;
        PC_Four    = {23'd0, Cur_PC} + 32'd4;
        Branch_Sel = Branch && AluResult[0];
        if (JalrSel)         BrPC = AluResult;
        else if (Branch_Sel) BrPC = PC_Imm;
        else                 BrPC = 32'd0;
        PcSel = JalrSel || Branch_Sel;
    end
endmodule
