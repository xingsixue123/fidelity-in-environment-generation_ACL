`default_nettype wire

module RefModule (
    input        [6:0] Opcode,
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
    localparam logic [6:0] OP_R     = 7'b0110011;
    localparam logic [6:0] OP_I     = 7'b0010011;
    localparam logic [6:0] OP_LW    = 7'b0000011;
    localparam logic [6:0] OP_SW    = 7'b0100011;
    localparam logic [6:0] OP_BR    = 7'b1100011;
    localparam logic [6:0] OP_JAL   = 7'b1101111;
    localparam logic [6:0] OP_JALR  = 7'b1100111;
    localparam logic [6:0] OP_LUI   = 7'b0110111;
    localparam logic [6:0] OP_AUIPC = 7'b0010111;

    always @(*) begin
        //            ALUSrc MemtoReg RegWrite MemRead MemWrite ALUOp Branch JalrSel RWSel
        case (Opcode)
            OP_R:     {ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel} = {1'b0,1'b0,1'b1,1'b0,1'b0,2'b10,1'b0,1'b0,2'b00};
            OP_I:     {ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel} = {1'b1,1'b0,1'b1,1'b0,1'b0,2'b10,1'b0,1'b0,2'b00};
            OP_LW:    {ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel} = {1'b1,1'b1,1'b1,1'b1,1'b0,2'b00,1'b0,1'b0,2'b00};
            OP_SW:    {ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel} = {1'b1,1'b0,1'b0,1'b0,1'b1,2'b00,1'b0,1'b0,2'b00};
            OP_BR:    {ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel} = {1'b0,1'b0,1'b0,1'b0,1'b0,2'b01,1'b1,1'b0,2'b00};
            OP_JAL:   {ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel} = {1'b0,1'b0,1'b1,1'b0,1'b0,2'b11,1'b1,1'b0,2'b01};
            OP_JALR:  {ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel} = {1'b1,1'b0,1'b1,1'b0,1'b0,2'b00,1'b0,1'b1,2'b01};
            OP_LUI:   {ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel} = {1'b0,1'b0,1'b1,1'b0,1'b0,2'b11,1'b0,1'b0,2'b10};
            OP_AUIPC: {ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel} = {1'b0,1'b0,1'b1,1'b0,1'b0,2'b00,1'b0,1'b0,2'b11};
            // Unlisted opcode: ALUSrc is "0 for every other opcode"; no register/memory write,
            // no memory read, no branch/jalr.  Pure datapath selects (MemtoReg, ALUOp, RWSel)
            // are not defined by the prompt -> don't care.
            default:  {ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel} = {1'b0,1'bx,1'b0,1'b0,1'b0,2'bxx,1'b0,1'b0,2'bxx};
        endcase
    end
endmodule
