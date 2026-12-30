module RefModule(
  input  [6:0] Opcode,
  output logic ALUSrc,
  output logic MemtoReg,
  output logic RegWrite,
  output logic MemRead,
  output logic MemWrite,
  output logic [1:0] ALUOp,
  output logic Branch,
  output logic JalrSel,
  output logic [1:0] RWSel
);
  localparam [6:0] OP_AUIPC=7'b0010111, OP_LUI=7'b0110111, OP_JAL=7'b1101111,
                   OP_JALR=7'b1100111, OP_BRANCH=7'b1100011, OP_LOAD=7'b0000011,
                   OP_STORE=7'b0100011, OP_IMM=7'b0010011, OP_REG=7'b0110011;
  always @(*) begin
    ALUSrc = (Opcode==OP_LOAD || Opcode==OP_STORE || Opcode==OP_IMM || Opcode==OP_JALR);
    MemtoReg = (Opcode==OP_LOAD);
    RegWrite = (Opcode==OP_LOAD || Opcode==OP_IMM || Opcode==OP_REG || Opcode==OP_JAL ||
                Opcode==OP_JALR || Opcode==OP_LUI || Opcode==OP_AUIPC);
    MemRead = (Opcode==OP_LOAD);
    MemWrite = (Opcode==OP_STORE);
    Branch = (Opcode==OP_BRANCH || Opcode==OP_JAL);
    JalrSel = (Opcode==OP_JALR);
    RWSel = (Opcode==OP_JAL || Opcode==OP_JALR) ? 2'b01 :
            (Opcode==OP_LUI) ? 2'b10 :
            (Opcode==OP_AUIPC) ? 2'b11 : 2'b00;
    ALUOp = (Opcode==OP_BRANCH) ? 2'b01 :
            (Opcode==OP_JAL || Opcode==OP_LUI) ? 2'b11 :
            (Opcode==OP_IMM || Opcode==OP_REG) ? 2'b10 : 2'b00;
  end
endmodule
