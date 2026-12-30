`default_nettype wire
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
    localparam [6:0] OP_R     = 7'b0110011;
    localparam [6:0] OP_I     = 7'b0010011;
    localparam [6:0] OP_LW    = 7'b0000011;
    localparam [6:0] OP_SW    = 7'b0100011;
    localparam [6:0] OP_BR    = 7'b1100011;
    localparam [6:0] OP_JAL   = 7'b1101111;
    localparam [6:0] OP_JALR  = 7'b1100111;
    localparam [6:0] OP_LUI   = 7'b0110111;
    localparam [6:0] OP_AUIPC = 7'b0010111;

    wire is_r = (Opcode == OP_R),   is_i = (Opcode == OP_I);
    wire is_lw = (Opcode == OP_LW), is_sw = (Opcode == OP_SW);
    wire is_br = (Opcode == OP_BR), is_jal = (Opcode == OP_JAL);
    wire is_jalr = (Opcode == OP_JALR), is_lui = (Opcode == OP_LUI);
    wire is_auipc = (Opcode == OP_AUIPC);

    assign ALUSrc   = is_lw | is_sw | is_i | is_jalr;
    assign MemtoReg = is_lw;
    assign RegWrite = is_r | is_i | is_lw | is_jal | is_jalr | is_lui | is_auipc;
    assign MemRead  = is_lw;
    assign MemWrite = is_sw;
    assign ALUOp    = is_br ? 2'b01 : (is_r | is_i) ? 2'b10 : (is_jal | is_lui) ? 2'b11 : 2'b00;
    assign Branch   = is_br | is_jal;
    assign JalrSel  = is_jalr;
    assign RWSel    = (is_jal | is_jalr) ? 2'b01 : is_lui ? 2'b10 : is_auipc ? 2'b11 : 2'b00;
endmodule
