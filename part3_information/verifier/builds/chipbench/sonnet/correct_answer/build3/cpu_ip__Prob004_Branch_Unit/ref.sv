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
    wire [31:0] pc_ext = {23'd0, Cur_PC};
    wire        take_br = Branch & AluResult[0];

    assign PC_Imm  = pc_ext + Imm;
    assign PC_Four = pc_ext + 32'd4;
    assign PcSel   = JalrSel | take_br;
    assign BrPC    = JalrSel ? AluResult :
                     take_br ? PC_Imm    : 32'd0;
endmodule
