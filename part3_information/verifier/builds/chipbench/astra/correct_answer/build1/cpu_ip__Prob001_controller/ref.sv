// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input [6:0] Opcode,
    output reg ALUSrc,
    output reg MemtoReg,
    output reg RegWrite,
    output reg MemRead,
    output reg MemWrite,
    output reg [1:0] ALUOp,
    output reg Branch,
    output reg JalrSel,
    output reg [1:0] RWSel
);
always @* begin
 ALUSrc=(Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h13 || Opcode==7'h67);
 MemtoReg=(Opcode==7'h03); MemRead=MemtoReg; MemWrite=(Opcode==7'h23);
 RegWrite=(Opcode==7'h33 || Opcode==7'h13 || Opcode==7'h03 || Opcode==7'h6f || Opcode==7'h67 || Opcode==7'h37 || Opcode==7'h17);
 Branch=(Opcode==7'h63 || Opcode==7'h6f); JalrSel=(Opcode==7'h67);
 case(Opcode) 7'h63:ALUOp=1;7'h33,7'h13:ALUOp=2;7'h6f,7'h37:ALUOp=3;default:ALUOp=0;endcase
 case(Opcode) 7'h6f,7'h67:RWSel=1;7'h37:RWSel=2;7'h17:RWSel=3;default:RWSel=0;endcase
 end
endmodule
