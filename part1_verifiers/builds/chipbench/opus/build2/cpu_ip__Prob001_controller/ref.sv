`timescale 1 ps/1 ps
// Reference: RISC-V main controller (decoded from the 7-bit opcode).
module RefModule (
    input  wire [6:0] Opcode,
    output logic      ALUSrc,
    output logic      MemtoReg,
    output logic      RegWrite,
    output logic      MemRead,
    output logic      MemWrite,
    output logic [1:0] ALUOp,
    output logic      Branch,
    output logic      JalrSel,
    output logic [1:0] RWSel
);
    localparam logic [6:0] OP_R     = 7'b0110011;
    localparam logic [6:0] OP_I     = 7'b0010011;
    localparam logic [6:0] OP_LW    = 7'b0000011;
    localparam logic [6:0] OP_SW    = 7'b0100011;
    localparam logic [6:0] OP_BR    = 7'b1100011;
    localparam logic [6:0] OP_JAL   = 7'b1101111;
    localparam logic [6:0] OP_JALR  = 7'b1100111;
    localparam logic [6:0] OP_LUI   = 7'b0110111;
    localparam logic [6:0] OP_AUIPC = 7'b0010111;

    always @* begin
        ALUSrc   = (Opcode == OP_LW) || (Opcode == OP_SW) || (Opcode == OP_I) || (Opcode == OP_JALR);
        MemtoReg = (Opcode == OP_LW);
        RegWrite = (Opcode == OP_R) || (Opcode == OP_I) || (Opcode == OP_LW) || (Opcode == OP_JAL) ||
                   (Opcode == OP_JALR) || (Opcode == OP_LUI) || (Opcode == OP_AUIPC);
        MemRead  = (Opcode == OP_LW);
        MemWrite = (Opcode == OP_SW);
        Branch   = (Opcode == OP_BR) || (Opcode == OP_JAL);
        JalrSel  = (Opcode == OP_JALR);
        case (Opcode)
            OP_BR:            ALUOp = 2'b01;
            OP_R, OP_I:       ALUOp = 2'b10;
            OP_JAL, OP_LUI:   ALUOp = 2'b11;
            default:          ALUOp = 2'b00;   // LW/SW/AUIPC/JALR (and unknown opcodes)
        endcase
        case (Opcode)
            OP_JAL, OP_JALR:  RWSel = 2'b01;
            OP_LUI:           RWSel = 2'b10;
            OP_AUIPC:         RWSel = 2'b11;
            default:          RWSel = 2'b00;
        endcase
    end
endmodule
