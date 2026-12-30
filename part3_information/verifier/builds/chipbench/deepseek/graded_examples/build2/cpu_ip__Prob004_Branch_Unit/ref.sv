module RefModule #(
    parameter PC_W = 9
)(
    input  [PC_W-1:0] Cur_PC,
    input  [31:0] Imm,
    input  JalrSel,
    input  Branch,
    input  [31:0] AluResult,
    output [31:0] PC_Imm,
    output [31:0] PC_Four,
    output [31:0] BrPC,
    output PcSel
);
    wire [31:0] pc_full = {{(32-PC_W){1'b0}}, Cur_PC};
    wire branch_sel = Branch && AluResult[0];
    assign PC_Imm = pc_full + Imm;
    assign PC_Four = pc_full + 32'd4;
    assign BrPC = JalrSel ? AluResult : (branch_sel ? PC_Imm : 32'd0);
    assign PcSel = JalrSel || branch_sel;
endmodule
