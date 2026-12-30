// Reference model: RISC-V main controller (purely combinational).
// Outputs that the specification leaves open are driven to 'x' (don't care):
//  - for opcodes other than the nine listed ones only ALUSrc (=0) is specified;
//  - MemtoReg / RWSel are not checked for SW and BR (no register write-back), and
//    MemtoReg is not checked for JAL/JALR/LUI/AUIPC (write-back value selected by RWSel).
module RefModule (
    input  [6:0] Opcode,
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
        ALUSrc = 1'b0; MemtoReg = 1'b0; RegWrite = 1'b0; MemRead = 1'b0; MemWrite = 1'b0;
        ALUOp = 2'b00; Branch = 1'b0; JalrSel = 1'b0; RWSel = 2'b00;
        case (Opcode)
            7'b0110011: begin                     // R-type
                RegWrite = 1'b1; ALUOp = 2'b10; end
            7'b0010011: begin                     // I-type
                ALUSrc = 1'b1; RegWrite = 1'b1; ALUOp = 2'b10; end
            7'b0000011: begin                     // LW
                ALUSrc = 1'b1; MemtoReg = 1'b1; RegWrite = 1'b1; MemRead = 1'b1; end
            7'b0100011: begin                     // SW
                ALUSrc = 1'b1; MemWrite = 1'b1; MemtoReg = 1'bx; RWSel = 2'bxx; end
            7'b1100011: begin                     // BR
                ALUOp = 2'b01; Branch = 1'b1; MemtoReg = 1'bx; RWSel = 2'bxx; end
            7'b1101111: begin                     // JAL
                RegWrite = 1'b1; ALUOp = 2'b11; Branch = 1'b1; RWSel = 2'b01; MemtoReg = 1'bx; end
            7'b1100111: begin                     // JALR
                ALUSrc = 1'b1; RegWrite = 1'b1; JalrSel = 1'b1; RWSel = 2'b01; MemtoReg = 1'bx; end
            7'b0110111: begin                     // LUI
                RegWrite = 1'b1; ALUOp = 2'b11; RWSel = 2'b10; MemtoReg = 1'bx; end
            7'b0010111: begin                     // AUIPC
                RegWrite = 1'b1; ALUOp = 2'b00; RWSel = 2'b11; MemtoReg = 1'bx; end
            default: begin                        // unlisted opcode: only ALUSrc=0 is specified
                MemtoReg = 1'bx; RegWrite = 1'bx; MemRead = 1'bx; MemWrite = 1'bx;
                ALUOp = 2'bxx; Branch = 1'bx; JalrSel = 1'bx; RWSel = 2'bxx;
            end
        endcase
    end
endmodule
