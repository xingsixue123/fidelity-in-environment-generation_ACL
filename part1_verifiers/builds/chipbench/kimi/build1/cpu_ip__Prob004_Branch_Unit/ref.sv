module RefModule(input logic [8:0] Cur_PC, input logic [31:0] Imm,
    input logic JalrSel, Branch, input logic [31:0] AluResult,
    output logic [31:0] PC_Imm, PC_Four, BrPC, output logic PcSel);
    always_comb begin
        PC_Imm = {23'b0,Cur_PC} + Imm;
        PC_Four = {23'b0,Cur_PC} + 32'd4;
        PcSel = JalrSel | (Branch & AluResult[0]);
        if (JalrSel) BrPC = AluResult;
        else if (Branch && AluResult[0]) BrPC = PC_Imm;
        else BrPC = 0;
    end
endmodule
