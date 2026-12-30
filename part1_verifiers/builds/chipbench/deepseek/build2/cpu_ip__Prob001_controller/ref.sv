module RefModule (
  input  [6:0] Opcode,
  output ALUSrc,
  output MemtoReg,
  output RegWrite,
  output MemRead,
  output MemWrite,
  output [1:0] ALUOp,
  output Branch,
  output JalrSel,
  output [1:0] RWSel
);
  localparam [6:0] OP_LUI    = 7'b0110111;
  localparam [6:0] OP_AUIPC  = 7'b0010111;
  localparam [6:0] OP_JAL    = 7'b1101111;
  localparam [6:0] OP_JALR   = 7'b1100111;
  localparam [6:0] OP_BRANCH = 7'b1100011;
  localparam [6:0] OP_LOAD   = 7'b0000011;
  localparam [6:0] OP_STORE  = 7'b0100011;
  localparam [6:0] OP_IMM    = 7'b0010011;
  localparam [6:0] OP_REG    = 7'b0110011;

  assign ALUSrc   = (Opcode == OP_LOAD) || (Opcode == OP_STORE) ||
                    (Opcode == OP_IMM)  || (Opcode == OP_JALR);
  assign MemtoReg = (Opcode == OP_LOAD);
  assign RegWrite = (Opcode == OP_REG)   || (Opcode == OP_IMM)   ||
                    (Opcode == OP_LOAD)  || (Opcode == OP_JAL)   ||
                    (Opcode == OP_JALR)  || (Opcode == OP_LUI)   ||
                    (Opcode == OP_AUIPC);
  assign MemRead  = (Opcode == OP_LOAD);
  assign MemWrite = (Opcode == OP_STORE);
  assign Branch   = (Opcode == OP_BRANCH) || (Opcode == OP_JAL);
  assign JalrSel  = (Opcode == OP_JALR);

  reg [1:0] aluop_r;
  reg [1:0] rwsel_r;
  always @(*) begin
    aluop_r = 2'b00;
    rwsel_r = 2'b00;
    case (Opcode)
      OP_BRANCH: aluop_r = 2'b01;
      OP_REG,
      OP_IMM:    aluop_r = 2'b10;
      OP_JAL,
      OP_LUI:    aluop_r = 2'b11;
      default:   aluop_r = 2'b00;
    endcase
    case (Opcode)
      OP_JAL,
      OP_JALR:   rwsel_r = 2'b01;
      OP_LUI:    rwsel_r = 2'b10;
      OP_AUIPC:  rwsel_r = 2'b11;
      default:   rwsel_r = 2'b00;
    endcase
  end
  assign ALUOp = aluop_r;
  assign RWSel = rwsel_r;
endmodule
