module RefModule(
    input  wire [8:0]  Cur_PC,
    input  wire [31:0] Imm,
    input  wire        JalrSel,
    input  wire        Branch,
    input  wire [31:0] AluResult,
    output wire [31:0] PC_Imm,
    output wire [31:0] PC_Four,
    output wire [31:0] BrPC,
    output wire        PcSel
);
    wire branch_sel = Branch && AluResult[0];
    assign PC_Imm  = {23'd0, Cur_PC} + Imm;
    assign PC_Four = {23'd0, Cur_PC} + 32'd4;
    assign BrPC    = JalrSel ? AluResult : (branch_sel ? PC_Imm : 32'd0);
    assign PcSel   = JalrSel || branch_sel;
endmodule
