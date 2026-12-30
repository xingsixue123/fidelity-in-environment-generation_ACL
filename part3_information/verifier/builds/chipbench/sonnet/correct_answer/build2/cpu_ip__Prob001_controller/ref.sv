// Reference model: RISC-V main controller (standard RV32 opcodes).
//   R 0110011, I 0010011, LW 0000011, SW 0100011, BR 1100011, JAL 1101111, JALR 1100111, LUI 0110111, AUIPC 0010111
// Opcodes not listed above produce all-zero outputs here (only ALUSrc=0 is pinned down by the prompt for them).
module RefModule (
    input  [6:0] Opcode,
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
    always @(*) begin
        ALUSrc = 1'b0; MemtoReg = 1'b0; RegWrite = 1'b0; MemRead = 1'b0; MemWrite = 1'b0;
        ALUOp = 2'b00; Branch = 1'b0; JalrSel = 1'b0; RWSel = 2'b00;
        case (Opcode)
            7'b0110011: begin RegWrite = 1'b1; ALUOp = 2'b10; end                                            // R-type
            7'b0010011: begin ALUSrc = 1'b1; RegWrite = 1'b1; ALUOp = 2'b10; end                             // I-type
            7'b0000011: begin ALUSrc = 1'b1; MemtoReg = 1'b1; RegWrite = 1'b1; MemRead = 1'b1; ALUOp = 2'b00; end // LW
            7'b0100011: begin ALUSrc = 1'b1; MemWrite = 1'b1; ALUOp = 2'b00; end                             // SW
            7'b1100011: begin Branch = 1'b1; ALUOp = 2'b01; end                                              // BR
            7'b1101111: begin RegWrite = 1'b1; Branch = 1'b1; ALUOp = 2'b11; RWSel = 2'b01; end              // JAL
            7'b1100111: begin ALUSrc = 1'b1; RegWrite = 1'b1; JalrSel = 1'b1; ALUOp = 2'b00; RWSel = 2'b01; end // JALR
            7'b0110111: begin RegWrite = 1'b1; ALUOp = 2'b11; RWSel = 2'b10; end                             // LUI
            7'b0010111: begin RegWrite = 1'b1; ALUOp = 2'b00; RWSel = 2'b11; end                             // AUIPC
            default: ;
        endcase
    end
endmodule
