`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: RISC-V main controller (combinational decode of the 7-bit opcode).
module RefModule (
    input  [6:0] Opcode,
    output reg       ALUSrc,
    output reg       MemtoReg,
    output reg       RegWrite,
    output reg       MemRead,
    output reg       MemWrite,
    output reg [1:0] ALUOp,
    output reg       Branch,
    output reg       JalrSel,
    output reg [1:0] RWSel
);
    localparam [6:0] OP_R     = 7'b0110011,
                     OP_I     = 7'b0010011,
                     OP_LW    = 7'b0000011,
                     OP_SW    = 7'b0100011,
                     OP_BR    = 7'b1100011,
                     OP_JAL   = 7'b1101111,
                     OP_JALR  = 7'b1100111,
                     OP_LUI   = 7'b0110111,
                     OP_AUIPC = 7'b0010111;

    always @(*) begin
        ALUSrc   = (Opcode == OP_LW) || (Opcode == OP_SW) || (Opcode == OP_I) || (Opcode == OP_JALR);
        MemtoReg = (Opcode == OP_LW);
        RegWrite = (Opcode == OP_R) || (Opcode == OP_I) || (Opcode == OP_LW) || (Opcode == OP_JAL) ||
                   (Opcode == OP_JALR) || (Opcode == OP_LUI) || (Opcode == OP_AUIPC);
        MemRead  = (Opcode == OP_LW);
        MemWrite = (Opcode == OP_SW);
        case (Opcode)
            OP_BR:                ALUOp = 2'b01;
            OP_R, OP_I:           ALUOp = 2'b10;
            OP_JAL, OP_LUI:       ALUOp = 2'b11;
            default:              ALUOp = 2'b00;   // LW, SW, AUIPC, JALR (and others)
        endcase
        Branch   = (Opcode == OP_BR) || (Opcode == OP_JAL);
        JalrSel  = (Opcode == OP_JALR);
        case (Opcode)
            OP_JAL, OP_JALR: RWSel = 2'b01;
            OP_LUI:          RWSel = 2'b10;
            OP_AUIPC:        RWSel = 2'b11;
            default:         RWSel = 2'b00;
        endcase
    end
endmodule
