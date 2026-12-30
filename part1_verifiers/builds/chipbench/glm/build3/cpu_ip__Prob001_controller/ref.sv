module RefModule (
    input wire clk,
    input logic [6:0] Opcode,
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
        case (Opcode)
            7'b0000011: begin ALUSrc=1; MemtoReg=1; RegWrite=1; MemRead=1; MemWrite=0; ALUOp=2'b00; Branch=0; JalrSel=0; RWSel=2'b00; end
            7'b0100011: begin ALUSrc=1; MemtoReg=0; RegWrite=0; MemRead=0; MemWrite=1; ALUOp=2'b00; Branch=0; JalrSel=0; RWSel=2'b00; end
            7'b0010011: begin ALUSrc=1; MemtoReg=0; RegWrite=1; MemRead=0; MemWrite=0; ALUOp=2'b10; Branch=0; JalrSel=0; RWSel=2'b00; end
            7'b1100111: begin ALUSrc=1; MemtoReg=0; RegWrite=1; MemRead=0; MemWrite=0; ALUOp=2'b00; Branch=0; JalrSel=1; RWSel=2'b01; end
            7'b0110011: begin ALUSrc=0; MemtoReg=0; RegWrite=1; MemRead=0; MemWrite=0; ALUOp=2'b10; Branch=0; JalrSel=0; RWSel=2'b00; end
            7'b1100011: begin ALUSrc=0; MemtoReg=0; RegWrite=0; MemRead=0; MemWrite=0; ALUOp=2'b01; Branch=1; JalrSel=0; RWSel=2'b00; end
            7'b1101111: begin ALUSrc=0; MemtoReg=0; RegWrite=1; MemRead=0; MemWrite=0; ALUOp=2'b11; Branch=1; JalrSel=0; RWSel=2'b01; end
            7'b0110111: begin ALUSrc=0; MemtoReg=0; RegWrite=1; MemRead=0; MemWrite=0; ALUOp=2'b11; Branch=0; JalrSel=0; RWSel=2'b10; end
            7'b0010111: begin ALUSrc=0; MemtoReg=0; RegWrite=1; MemRead=0; MemWrite=0; ALUOp=2'b00; Branch=0; JalrSel=0; RWSel=2'b11; end
            default: begin ALUSrc=0; MemtoReg=0; RegWrite=0; MemRead=0; MemWrite=0; ALUOp=2'b00; Branch=0; JalrSel=0; RWSel=2'b00; end
        endcase
    end
endmodule

