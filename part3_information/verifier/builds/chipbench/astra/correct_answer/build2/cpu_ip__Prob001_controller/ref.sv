`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire [6:0] Opcode,
    output logic ALUSrc,
    output logic MemtoReg,
    output logic RegWrite,
    output logic MemRead,
    output logic MemWrite,
    output logic [1:0] ALUOp,
    output logic Branch,
    output logic JalrSel,
    output logic [1:0] RWSel
);

always @* begin
 ALUSrc=(Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h13 || Opcode==7'h67);
 MemtoReg=(Opcode==7'h03); MemRead=MemtoReg; MemWrite=(Opcode==7'h23);
 RegWrite=(Opcode==7'h33 || Opcode==7'h13 || Opcode==7'h03 || Opcode==7'h6f || Opcode==7'h67 || Opcode==7'h37 || Opcode==7'h17);
 Branch=(Opcode==7'h63 || Opcode==7'h6f); JalrSel=(Opcode==7'h67);
 case(Opcode) 7'h63:ALUOp=1; 7'h33,7'h13:ALUOp=2; 7'h6f,7'h37:ALUOp=3; default:ALUOp=0; endcase
 case(Opcode) 7'h6f,7'h67:RWSel=1; 7'h37:RWSel=2; 7'h17:RWSel=3; default:RWSel=0; endcase
end
endmodule
