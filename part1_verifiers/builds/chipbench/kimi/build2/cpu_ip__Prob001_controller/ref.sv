module RefModule(
    input logic [6:0] Opcode,
    output logic ALUSrc, MemtoReg, RegWrite, MemRead, MemWrite,
    output logic [1:0] ALUOp,
    output logic Branch, JalrSel,
    output logic [1:0] RWSel
);
    always_comb begin
        ALUSrc = 0; MemtoReg = 0; RegWrite = 0; MemRead = 0; MemWrite = 0;
        ALUOp = 0; Branch = 0; JalrSel = 0; RWSel = 0;
        case (Opcode)
            7'h03: begin ALUSrc=1; MemtoReg=1; RegWrite=1; MemRead=1; end
            7'h13: begin ALUSrc=1; RegWrite=1; ALUOp=2; end
            7'h23: begin ALUSrc=1; MemWrite=1; end
            7'h33: begin RegWrite=1; ALUOp=2; end
            7'h63: begin Branch=1; ALUOp=1; end
            7'h6f: begin RegWrite=1; Branch=1; ALUOp=3; RWSel=1; end
            7'h67: begin ALUSrc=1; RegWrite=1; JalrSel=1; RWSel=1; end
            7'h37: begin RegWrite=1; ALUOp=3; RWSel=2; end
            7'h17: begin RegWrite=1; ALUOp=0; RWSel=3; end
            default: ;
        endcase
    end
endmodule
