// Reference model: RISC-V main controller (7-bit opcode -> control signals)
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
    always @(*) begin
        ALUSrc   = 1'b0;
        MemtoReg = 1'b0;
        RegWrite = 1'b0;
        MemRead  = 1'b0;
        MemWrite = 1'b0;
        ALUOp    = 2'b00;
        Branch   = 1'b0;
        JalrSel  = 1'b0;
        RWSel    = 2'b00;
        case (Opcode)
            7'b0110011: begin // R-type
                RegWrite = 1'b1; ALUOp = 2'b10;
            end
            7'b0010011: begin // I-type ALU
                ALUSrc = 1'b1; RegWrite = 1'b1; ALUOp = 2'b10;
            end
            7'b0000011: begin // LW
                ALUSrc = 1'b1; MemtoReg = 1'b1; RegWrite = 1'b1; MemRead = 1'b1; ALUOp = 2'b00;
            end
            7'b0100011: begin // SW
                ALUSrc = 1'b1; MemWrite = 1'b1; ALUOp = 2'b00;
            end
            7'b1100011: begin // BR
                ALUOp = 2'b01; Branch = 1'b1;
            end
            7'b1101111: begin // JAL
                RegWrite = 1'b1; ALUOp = 2'b11; Branch = 1'b1; RWSel = 2'b01;
            end
            7'b1100111: begin // JALR
                ALUSrc = 1'b1; RegWrite = 1'b1; ALUOp = 2'b00; JalrSel = 1'b1; RWSel = 2'b01;
            end
            7'b0110111: begin // LUI
                RegWrite = 1'b1; ALUOp = 2'b11; RWSel = 2'b10;
            end
            7'b0010111: begin // AUIPC
                RegWrite = 1'b1; ALUOp = 2'b00; RWSel = 2'b11;
            end
            default: ; // other opcodes: only ALUSrc==0 is specified
        endcase
    end
endmodule
