// Reference model: branch unit (purely combinational)
module RefModule (
    input  [8:0]  Cur_PC,
    input  [31:0] Imm,
    input         JalrSel,
    input         Branch,
    input  [31:0] AluResult,
    output logic [31:0] PC_Imm,
    output logic [31:0] PC_Four,
    output logic [31:0] BrPC,
    output logic        PcSel
);
    logic [31:0] pc32;
    logic        branch_sel;
    always @(*) begin
        pc32       = {23'd0, Cur_PC};
        PC_Imm     = pc32 + Imm;
        PC_Four    = pc32 + 32'd4;
        branch_sel = Branch && AluResult[0];
        if (JalrSel)         BrPC = AluResult;
        else if (branch_sel) BrPC = PC_Imm;
        else                 BrPC = 32'd0;
        PcSel = JalrSel || branch_sel;
    end
endmodule
