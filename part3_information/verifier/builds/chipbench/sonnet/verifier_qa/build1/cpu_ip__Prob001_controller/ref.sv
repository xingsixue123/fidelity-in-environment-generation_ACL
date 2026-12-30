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

    reg       r_alusrc, r_memtoreg, r_regwrite, r_memread, r_memwrite, r_branch, r_jalrsel;
    reg [1:0] r_aluop, r_rwsel;

    always @(*) begin
        r_alusrc = 1'b0; r_memtoreg = 1'b0; r_regwrite = 1'b0; r_memread = 1'b0;
        r_memwrite = 1'b0; r_aluop = 2'b00; r_branch = 1'b0; r_jalrsel = 1'b0; r_rwsel = 2'b00;
        case (Opcode)
            OP_R:     begin r_regwrite = 1'b1; r_aluop = 2'b10; end
            OP_I:     begin r_alusrc = 1'b1; r_regwrite = 1'b1; r_aluop = 2'b10; end
            OP_LW:    begin r_alusrc = 1'b1; r_memtoreg = 1'b1; r_regwrite = 1'b1; r_memread = 1'b1; r_aluop = 2'b00; end
            OP_SW:    begin r_alusrc = 1'b1; r_memwrite = 1'b1; r_aluop = 2'b00; end
            OP_BR:    begin r_aluop = 2'b01; r_branch = 1'b1; end
            OP_JAL:   begin r_regwrite = 1'b1; r_aluop = 2'b11; r_branch = 1'b1; r_rwsel = 2'b01; end
            OP_JALR:  begin r_alusrc = 1'b1; r_regwrite = 1'b1; r_aluop = 2'b00; r_jalrsel = 1'b1; r_rwsel = 2'b01; end
            OP_LUI:   begin r_regwrite = 1'b1; r_aluop = 2'b11; r_rwsel = 2'b10; end
            OP_AUIPC: begin r_regwrite = 1'b1; r_aluop = 2'b00; r_rwsel = 2'b11; end
            default: ;
        endcase
    end

    assign ALUSrc = r_alusrc;
    assign MemtoReg = r_memtoreg;
    assign RegWrite = r_regwrite;
    assign MemRead = r_memread;
    assign MemWrite = r_memwrite;
    assign ALUOp = r_aluop;
    assign Branch = r_branch;
    assign JalrSel = r_jalrsel;
    assign RWSel = r_rwsel;
endmodule
