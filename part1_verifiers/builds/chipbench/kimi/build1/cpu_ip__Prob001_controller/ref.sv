module RefModule(
    input logic [6:0] Opcode,
    output logic ALUSrc, MemtoReg, RegWrite, MemRead, MemWrite,
    output logic [1:0] ALUOp,
    output logic Branch, JalrSel,
    output logic [1:0] RWSel
);
    always_comb begin
        ALUSrc = 0; MemtoReg = 0; RegWrite = 0; MemRead = 0;
        MemWrite = 0; ALUOp = 0; Branch = 0; JalrSel = 0; RWSel = 0;
        case (Opcode)
            7'b0110011: begin RegWrite = 1; ALUOp = 2'b10; end
            7'b0010011: begin ALUSrc = 1; RegWrite = 1; ALUOp = 2'b10; end
            7'b0000011: begin ALUSrc = 1; MemtoReg = 1; RegWrite = 1; MemRead = 1; end
            7'b0100011: begin ALUSrc = 1; MemWrite = 1; end
            7'b1100011: begin ALUOp = 2'b01; Branch = 1; end
            7'b1101111: begin RegWrite = 1; ALUOp = 2'b11; Branch = 1; RWSel = 2'b01; end
            7'b1100111: begin ALUSrc = 1; RegWrite = 1; JalrSel = 1; RWSel = 2'b01; end
            7'b0110111: begin RegWrite = 1; ALUOp = 2'b11; RWSel = 2'b10; end
            7'b0010111: begin RegWrite = 1; RWSel = 2'b11; end
            default: begin end
        endcase
    end
endmodule
