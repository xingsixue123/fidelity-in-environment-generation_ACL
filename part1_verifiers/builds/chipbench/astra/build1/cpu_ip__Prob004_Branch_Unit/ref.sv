// Behavioral oracle derived from the task prompt.
module RefModule (
    input wire [9-1:0] Cur_PC,
    input wire [32-1:0] Imm,
    input wire JalrSel,
    input wire Branch,
    input wire [32-1:0] AluResult,
    output logic [32-1:0] PC_Imm,
    output logic [32-1:0] PC_Four,
    output logic [32-1:0] BrPC,
    output logic PcSel
);
always @* begin
 PC_Imm={23'b0,Cur_PC}+Imm;
 PC_Four={23'b0,Cur_PC}+32'd4;
 PcSel=JalrSel || (Branch && AluResult[0]);
 BrPC=JalrSel?AluResult:((Branch && AluResult[0])?PC_Imm:32'd0);
end
endmodule
