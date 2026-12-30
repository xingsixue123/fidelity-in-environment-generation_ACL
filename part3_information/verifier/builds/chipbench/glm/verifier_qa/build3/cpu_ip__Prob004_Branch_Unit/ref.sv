module RefModule(input logic [8:0] Cur_PC, input logic [31:0] Imm,
    input logic JalrSel, Branch, input logic [31:0] AluResult,
    output logic [31:0] PC_Imm, PC_Four, BrPC, output logic PcSel);
    logic branch_sel;
    assign branch_sel = Branch && AluResult[0];
    assign PC_Imm = 32'(Cur_PC) + Imm;
    assign PC_Four = 32'(Cur_PC) + 32'd4;
    assign BrPC = JalrSel ? AluResult : (branch_sel ? PC_Imm : 32'd0);
    assign PcSel = JalrSel || branch_sel;
endmodule
