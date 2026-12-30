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

    localparam [6:0] OP_R_TYPE = 7'b0110011;
    localparam [6:0] OP_I_TYPE = 7'b0010011;
    localparam [6:0] OP_LW     = 7'b0000011;
    localparam [6:0] OP_SW     = 7'b0100011;
    localparam [6:0] OP_BR     = 7'b1100011;
    localparam [6:0] OP_JAL    = 7'b1101111;
    localparam [6:0] OP_JALR   = 7'b1100111;
    localparam [6:0] OP_LUI    = 7'b0110111;
    localparam [6:0] OP_AUIPC  = 7'b0010111;

    assign ALUSrc   = (Opcode == OP_LW) || (Opcode == OP_SW) || (Opcode == OP_I_TYPE) || (Opcode == OP_JALR);
    assign MemtoReg = (Opcode == OP_LW);
    assign RegWrite = (Opcode == OP_R_TYPE) || (Opcode == OP_I_TYPE) || (Opcode == OP_LW) ||
                      (Opcode == OP_JAL) || (Opcode == OP_JALR) || (Opcode == OP_LUI) || (Opcode == OP_AUIPC);
    assign MemRead  = (Opcode == OP_LW);
    assign MemWrite = (Opcode == OP_SW);
    assign ALUOp    = (Opcode == OP_BR)                          ? 2'b01 :
                      (Opcode == OP_R_TYPE || Opcode == OP_I_TYPE) ? 2'b10 :
                      (Opcode == OP_JAL || Opcode == OP_LUI)     ? 2'b11 :
                                                                   2'b00;
    assign Branch   = (Opcode == OP_BR) || (Opcode == OP_JAL);
    assign JalrSel  = (Opcode == OP_JALR);
    assign RWSel    = (Opcode == OP_JAL || Opcode == OP_JALR) ? 2'b01 :
                      (Opcode == OP_LUI)                      ? 2'b10 :
                      (Opcode == OP_AUIPC)                    ? 2'b11 :
                                                                2'b00;

endmodule
