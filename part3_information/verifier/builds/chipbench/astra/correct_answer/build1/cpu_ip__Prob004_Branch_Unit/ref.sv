// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input [8:0] Cur_PC,
    input [31:0] Imm,
    input JalrSel,
    input Branch,
    input [31:0] AluResult,
    output reg [31:0] PC_Imm,
    output reg [31:0] PC_Four,
    output reg [31:0] BrPC,
    output reg PcSel
);
always @* begin PC_Imm={23'd0,Cur_PC}+Imm;PC_Four={23'd0,Cur_PC}+32'd4;
 PcSel=JalrSel || (Branch && AluResult[0]); BrPC=JalrSel?AluResult:((Branch && AluResult[0])?PC_Imm:32'd0); end
endmodule
