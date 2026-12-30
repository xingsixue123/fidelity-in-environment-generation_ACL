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
    localparam logic [6:0] R_TYPE = 7'b0110011;
    localparam logic [6:0] I_TYPE = 7'b0010011;
    localparam logic [6:0] LW     = 7'b0000011;
    localparam logic [6:0] SW     = 7'b0100011;
    localparam logic [6:0] BR     = 7'b1100011;
    localparam logic [6:0] JAL    = 7'b1101111;
    localparam logic [6:0] JALR   = 7'b1100111;
    localparam logic [6:0] LUI    = 7'b0110111;
    localparam logic [6:0] AUIPC  = 7'b0010111;

    assign ALUSrc   = (Opcode == LW) || (Opcode == SW) || (Opcode == I_TYPE) || (Opcode == JALR);
    assign MemtoReg = (Opcode == LW);
    assign RegWrite = (Opcode == R_TYPE) || (Opcode == I_TYPE) || (Opcode == LW) ||
                      (Opcode == JAL) || (Opcode == JALR) || (Opcode == LUI) || (Opcode == AUIPC);
    assign MemRead  = (Opcode == LW);
    assign MemWrite = (Opcode == SW);
    assign ALUOp[0] = (Opcode == BR) || (Opcode == JAL) || (Opcode == LUI);
    assign ALUOp[1] = (Opcode == R_TYPE) || (Opcode == I_TYPE) || (Opcode == JAL) || (Opcode == LUI);
    assign Branch   = (Opcode == BR) || (Opcode == JAL);
    assign JalrSel  = (Opcode == JALR);
    assign RWSel[0] = (Opcode == JAL) || (Opcode == JALR) || (Opcode == AUIPC);
    assign RWSel[1] = (Opcode == LUI) || (Opcode == AUIPC);
endmodule
