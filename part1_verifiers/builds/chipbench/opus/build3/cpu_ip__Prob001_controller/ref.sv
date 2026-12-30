// Reference model: RISC-V main controller (decodes the 7-bit opcode).
// Outputs that the specification leaves open are driven to 'x (don't care):
//  - MemtoReg and RWSel for SW and BR (no register write back happens),
//  - MemtoReg, ALUOp and RWSel for opcodes that are not one of the 9 listed ones.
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
                     LW     = 7'b0000011,
                     SW     = 7'b0100011,
                     ITYPE  = 7'b0010011,
                     BR     = 7'b1100011,
                     JAL    = 7'b1101111,
                     JALR   = 7'b1100111,
                     LUI    = 7'b0110111,
                     AUIPC  = 7'b0010111;

    reg       alusrc, memtoreg, regwrite, memread, memwrite, branch, jalrsel;
    reg [1:0] aluop, rwsel;

    always @(*) begin
        alusrc = 1'b0; memtoreg = 1'b0; regwrite = 1'b0; memread = 1'b0; memwrite = 1'b0;
        branch = 1'b0; jalrsel = 1'b0; aluop = 2'b00; rwsel = 2'b00;
        case (Opcode)
            R_TYPE: begin regwrite = 1'b1; aluop = 2'b10; end
            ITYPE : begin alusrc = 1'b1; regwrite = 1'b1; aluop = 2'b10; end
            LW    : begin alusrc = 1'b1; memtoreg = 1'b1; regwrite = 1'b1; memread = 1'b1; aluop = 2'b00; end
            SW    : begin alusrc = 1'b1; memwrite = 1'b1; aluop = 2'b00; memtoreg = 1'bx; rwsel = 2'bxx; end
            BR    : begin branch = 1'b1; aluop = 2'b01; memtoreg = 1'bx; rwsel = 2'bxx; end
            JAL   : begin regwrite = 1'b1; branch = 1'b1; aluop = 2'b11; rwsel = 2'b01; end
            JALR  : begin alusrc = 1'b1; regwrite = 1'b1; jalrsel = 1'b1; aluop = 2'b00; rwsel = 2'b01; end
            LUI   : begin regwrite = 1'b1; aluop = 2'b11; rwsel = 2'b10; end
            AUIPC : begin regwrite = 1'b1; aluop = 2'b00; rwsel = 2'b11; end
            default: begin memtoreg = 1'bx; aluop = 2'bxx; rwsel = 2'bxx; end
        endcase
    end

    assign ALUSrc   = alusrc;
    assign MemtoReg = memtoreg;
    assign RegWrite = regwrite;
    assign MemRead  = memread;
    assign MemWrite = memwrite;
    assign ALUOp    = aluop;
    assign Branch   = branch;
    assign JalrSel  = jalrsel;
    assign RWSel    = rwsel;
endmodule
