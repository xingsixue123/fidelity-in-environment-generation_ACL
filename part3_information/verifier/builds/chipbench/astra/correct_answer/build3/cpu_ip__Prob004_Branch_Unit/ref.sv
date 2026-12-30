`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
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
 PC_Imm={23'b0,Cur_PC}+Imm; PC_Four={23'b0,Cur_PC}+32'd4;
 PcSel=JalrSel||(Branch&&AluResult[0]);
 if(JalrSel) BrPC=AluResult;
 else if(Branch&&AluResult[0]) BrPC=PC_Imm;
 else BrPC=0;
end

endmodule
