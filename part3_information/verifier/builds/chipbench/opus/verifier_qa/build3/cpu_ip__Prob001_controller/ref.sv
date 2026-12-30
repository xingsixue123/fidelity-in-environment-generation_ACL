// Reference: RISC-V main controller (combinational decode of the 7-bit opcode).
module RefModule (
    input  [6:0] Opcode,
    output       ALUSrc,
    output       MemtoReg,
    output       RegWrite,
    output       MemRead,
    output       MemWrite,
    output [1:0] ALUOp,
    output       Branch,
    output       JalrSel,
    output [1:0] RWSel
);
    localparam [6:0] R_TYPE = 7'b0110011,
                     I_TYPE = 7'b0010011,
                     LW     = 7'b0000011,
                     SW     = 7'b0100011,
                     BR     = 7'b1100011,
                     JAL    = 7'b1101111,
                     JALR   = 7'b1100111,
                     LUI    = 7'b0110111,
                     AUIPC  = 7'b0010111;

    assign ALUSrc   = (Opcode == LW) || (Opcode == SW) || (Opcode == I_TYPE) || (Opcode == JALR);
    assign MemtoReg = (Opcode == LW);
    assign RegWrite = (Opcode == R_TYPE) || (Opcode == I_TYPE) || (Opcode == LW) ||
                      (Opcode == JAL) || (Opcode == JALR) || (Opcode == LUI) || (Opcode == AUIPC);
    assign MemRead  = (Opcode == LW);
    assign MemWrite = (Opcode == SW);
    // 00: LW/SW/AUIPC/JALR, 01: branch, 10: R/I-type, 11: JAL/LUI
    assign ALUOp[1] = (Opcode == R_TYPE) || (Opcode == I_TYPE) || (Opcode == JAL) || (Opcode == LUI);
    assign ALUOp[0] = (Opcode == BR) || (Opcode == JAL) || (Opcode == LUI);
    assign Branch   = (Opcode == BR) || (Opcode == JAL);
    assign JalrSel  = (Opcode == JALR);
    // 00: register write back, 01: PC+4 (JAL/JALR), 10: imm (LUI), 11: PC+imm (AUIPC)
    assign RWSel[1] = (Opcode == LUI) || (Opcode == AUIPC);
    assign RWSel[0] = (Opcode == JAL) || (Opcode == JALR) || (Opcode == AUIPC);
endmodule
