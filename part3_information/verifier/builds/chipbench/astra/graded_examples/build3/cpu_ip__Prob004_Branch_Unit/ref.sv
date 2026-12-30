`timescale 1ns/1ps
// Behavioral oracle; all values are compared after event-queue settling.
module RefModule(
    input wire [8:0] Cur_PC,
    input wire [31:0] Imm,
    input wire JalrSel,
    input wire Branch,
    input wire [31:0] AluResult,
    output logic [31:0] PC_Imm,
    output logic [31:0] PC_Four,
    output logic [31:0] BrPC,
    output logic PcSel
);
always @* begin
 PC_Imm={23'b0,Cur_PC}+Imm; PC_Four={23'b0,Cur_PC}+32'd4;
 PcSel=JalrSel||(Branch&&AluResult[0]);
 BrPC=JalrSel?AluResult:((Branch&&AluResult[0])?PC_Imm:32'b0);
end
endmodule
