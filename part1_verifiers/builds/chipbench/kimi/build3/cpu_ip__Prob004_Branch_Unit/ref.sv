module RefModule(input [8:0] Cur_PC, input [31:0] Imm,
    input JalrSel, Branch, input [31:0] AluResult,
    output logic [31:0] PC_Imm, PC_Four, BrPC, output logic PcSel);
    logic branch_sel;
    always_comb begin
        PC_Imm = {23'b0,Cur_PC} + Imm;
        PC_Four = {23'b0,Cur_PC} + 32'd4;
        branch_sel = Branch && AluResult[0];
        PcSel = JalrSel || branch_sel;
        if (JalrSel) BrPC = AluResult;
        else if (branch_sel) BrPC = PC_Imm;
        else BrPC = 0;
    end
endmodule
