module RefModule(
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
        ALUSrc=0; MemtoReg=0; RegWrite=0; MemRead=0; MemWrite=0;
        ALUOp=2'b00; Branch=0; JalrSel=0; RWSel=2'b00;
        case (Opcode)
            7'b0000011: begin // LW
                ALUSrc=1; MemtoReg=1; RegWrite=1; MemRead=1; ALUOp=2'b00;
            end
            7'b0100011: begin // SW
                ALUSrc=1; MemWrite=1; ALUOp=2'b00;
            end
            7'b0010011: begin // I-type
                ALUSrc=1; RegWrite=1; ALUOp=2'b10;
            end
            7'b1100111: begin // JALR
                ALUSrc=1; RegWrite=1; ALUOp=2'b00; JalrSel=1; RWSel=2'b01;
            end
            7'b0110011: begin // R-type
                RegWrite=1; ALUOp=2'b10;
            end
            7'b1100011: begin // Branch
                ALUOp=2'b01; Branch=1;
            end
            7'b1101111: begin // JAL
                RegWrite=1; ALUOp=2'b11; Branch=1; RWSel=2'b01;
            end
            7'b0110111: begin // LUI
                RegWrite=1; ALUOp=2'b11; RWSel=2'b10;
            end
            7'b0010111: begin // AUIPC
                RegWrite=1; ALUOp=2'b00; RWSel=2'b11;
            end
            default: begin
            end
        endcase
    end
endmodule
