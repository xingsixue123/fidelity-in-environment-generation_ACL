module RefModule (
    input  wire [8:0]  Cur_PC,
    input  wire [31:0] Imm,
    input  wire        JalrSel,
    input  wire        Branch,
    input  wire [31:0] AluResult,
    output reg  [31:0] PC_Imm,
    output reg  [31:0] PC_Four,
    output reg  [31:0] BrPC,
    output reg         PcSel
);
    wire [31:0] pc32 = {23'd0, Cur_PC};
    wire branch_sel = Branch && AluResult[0];

    always @(*) begin
        PC_Imm  = pc32 + Imm;
        PC_Four = pc32 + 32'd4;
        if (JalrSel)
            BrPC = AluResult;
        else if (branch_sel)
            BrPC = PC_Imm;
        else
            BrPC = 32'd0;
        PcSel = JalrSel || branch_sel;
    end
endmodule
