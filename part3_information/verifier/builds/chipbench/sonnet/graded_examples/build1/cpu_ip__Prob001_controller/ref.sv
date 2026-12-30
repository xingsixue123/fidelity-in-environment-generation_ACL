`timescale 1ns/1ps
`default_nettype wire
module RefModule (
    input  wire [6:0] Opcode,
    output wire       ALUSrc,
    output wire       MemtoReg,
    output wire       RegWrite,
    output wire       MemRead,
    output wire       MemWrite,
    output wire [1:0] ALUOp,
    output wire       Branch,
    output wire       JalrSel,
    output wire [1:0] RWSel
);
    localparam [6:0] R_TYPE = 7'b0110011;
    localparam [6:0] I_TYPE = 7'b0010011;
    localparam [6:0] LW     = 7'b0000011;
    localparam [6:0] SW     = 7'b0100011;
    localparam [6:0] BR     = 7'b1100011;
    localparam [6:0] JAL    = 7'b1101111;
    localparam [6:0] JALR   = 7'b1100111;
    localparam [6:0] LUI    = 7'b0110111;
    localparam [6:0] AUIPC  = 7'b0010111;

    assign ALUSrc   = (Opcode == LW) || (Opcode == SW) || (Opcode == I_TYPE) || (Opcode == JALR);
    assign MemtoReg = (Opcode == LW);
    assign RegWrite = (Opcode == R_TYPE) || (Opcode == I_TYPE) || (Opcode == LW) ||
                      (Opcode == JAL) || (Opcode == JALR) || (Opcode == LUI) || (Opcode == AUIPC);
    assign MemRead  = (Opcode == LW);
    assign MemWrite = (Opcode == SW);
    assign ALUOp    = (Opcode == BR)                          ? 2'b01 :
                      (Opcode == R_TYPE || Opcode == I_TYPE)  ? 2'b10 :
                      (Opcode == JAL    || Opcode == LUI)     ? 2'b11 : 2'b00;
    assign Branch   = (Opcode == BR) || (Opcode == JAL);
    assign JalrSel  = (Opcode == JALR);
    assign RWSel    = (Opcode == JAL || Opcode == JALR) ? 2'b01 :
                      (Opcode == LUI)                   ? 2'b10 :
                      (Opcode == AUIPC)                 ? 2'b11 : 2'b00;
endmodule
