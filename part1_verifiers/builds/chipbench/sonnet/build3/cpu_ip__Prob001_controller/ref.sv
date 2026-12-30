// Reference: RISC-V main controller (decoded from the full 7-bit opcode).
// Opcodes: R-type 0110011, I-type 0010011, LW 0000011, SW 0100011, BR 1100011,
//          JAL 1101111, JALR 1100111, LUI 0110111, AUIPC 0010111.
// Any other opcode: every output is 0.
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
    wire r_type = (Opcode == 7'b0110011);
    wire i_type = (Opcode == 7'b0010011);
    wire lw     = (Opcode == 7'b0000011);
    wire sw     = (Opcode == 7'b0100011);
    wire br     = (Opcode == 7'b1100011);
    wire jal    = (Opcode == 7'b1101111);
    wire jalr   = (Opcode == 7'b1100111);
    wire lui    = (Opcode == 7'b0110111);
    wire auipc  = (Opcode == 7'b0010111);

    assign ALUSrc   = lw | sw | i_type | jalr;
    assign MemtoReg = lw;
    assign RegWrite = r_type | i_type | lw | jal | jalr | lui | auipc;
    assign MemRead  = lw;
    assign MemWrite = sw;
    assign ALUOp    = (r_type | i_type) ? 2'b10 :
                      br                ? 2'b01 :
                      (jal | lui)       ? 2'b11 : 2'b00;
    assign Branch   = br | jal;
    assign JalrSel  = jalr;
    assign RWSel    = (jal | jalr) ? 2'b01 :
                      lui          ? 2'b10 :
                      auipc        ? 2'b11 : 2'b00;
endmodule
