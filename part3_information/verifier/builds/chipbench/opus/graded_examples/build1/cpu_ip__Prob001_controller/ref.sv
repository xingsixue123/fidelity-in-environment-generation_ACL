module RefModule (
    input  logic [6:0] Opcode,
    output logic       ALUSrc,
    output logic       MemtoReg,
    output logic       RegWrite,
    output logic       MemRead,
    output logic       MemWrite,
    output logic [1:0] ALUOp,
    output logic       Branch,
    output logic       JalrSel,
    output logic [1:0] RWSel
);
    localparam logic [6:0] OP_R     = 7'b0110011; // R-type
    localparam logic [6:0] OP_I     = 7'b0010011; // I-type ALU
    localparam logic [6:0] OP_LW    = 7'b0000011; // loads
    localparam logic [6:0] OP_SW    = 7'b0100011; // stores
    localparam logic [6:0] OP_BR    = 7'b1100011; // conditional branches
    localparam logic [6:0] OP_JAL   = 7'b1101111;
    localparam logic [6:0] OP_JALR  = 7'b1100111;
    localparam logic [6:0] OP_LUI   = 7'b0110111;
    localparam logic [6:0] OP_AUIPC = 7'b0010111;

    // Any opcode not listed: all control signals 0.
    assign ALUSrc   = (Opcode == OP_LW) || (Opcode == OP_SW) || (Opcode == OP_I) || (Opcode == OP_JALR);
    assign MemtoReg = (Opcode == OP_LW);
    assign RegWrite = (Opcode == OP_R) || (Opcode == OP_I) || (Opcode == OP_LW) || (Opcode == OP_JAL) ||
                      (Opcode == OP_JALR) || (Opcode == OP_LUI) || (Opcode == OP_AUIPC);
    assign MemRead  = (Opcode == OP_LW);
    assign MemWrite = (Opcode == OP_SW);
    assign ALUOp    = (Opcode == OP_BR)                         ? 2'b01 :
                      ((Opcode == OP_R) || (Opcode == OP_I))    ? 2'b10 :
                      ((Opcode == OP_JAL) || (Opcode == OP_LUI)) ? 2'b11 : 2'b00;
    assign Branch   = (Opcode == OP_BR) || (Opcode == OP_JAL);
    assign JalrSel  = (Opcode == OP_JALR);
    assign RWSel    = ((Opcode == OP_JAL) || (Opcode == OP_JALR)) ? 2'b01 :
                      (Opcode == OP_LUI)                          ? 2'b10 :
                      (Opcode == OP_AUIPC)                        ? 2'b11 : 2'b00;
endmodule
