module RefModule(input logic [8:0] Cur_PC,input logic [31:0] Imm,input logic JalrSel,Branch,input logic [31:0] AluResult,output logic [31:0] PC_Imm,PC_Four,BrPC,output logic PcSel);
    logic branch_sel;
    always_comb begin
        PC_Imm={23'd0,Cur_PC}+Imm;
        PC_Four={23'd0,Cur_PC}+32'd4;
        branch_sel=Branch&AluResult[0];
        BrPC=JalrSel?AluResult:(branch_sel?PC_Imm:32'd0);
        PcSel=JalrSel|branch_sel;
    end
endmodule
