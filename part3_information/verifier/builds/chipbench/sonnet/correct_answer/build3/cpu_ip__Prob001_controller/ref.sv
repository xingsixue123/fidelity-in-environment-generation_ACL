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
    // packed control word: {ALUSrc, MemtoReg, RegWrite, MemRead, MemWrite, ALUOp, Branch, JalrSel, RWSel}
    reg [10:0] cw;
    assign {ALUSrc, MemtoReg, RegWrite, MemRead, MemWrite, ALUOp, Branch, JalrSel, RWSel} = cw;

    always @* begin
        case (Opcode)
            7'b0110011: cw = {1'b0, 1'b0, 1'b1, 1'b0, 1'b0, 2'b10, 1'b0, 1'b0, 2'b00}; // R-type
            7'b0010011: cw = {1'b1, 1'b0, 1'b1, 1'b0, 1'b0, 2'b10, 1'b0, 1'b0, 2'b00}; // I-type
            7'b0000011: cw = {1'b1, 1'b1, 1'b1, 1'b1, 1'b0, 2'b00, 1'b0, 1'b0, 2'b00}; // LW
            7'b0100011: cw = {1'b1, 1'b0, 1'b0, 1'b0, 1'b1, 2'b00, 1'b0, 1'b0, 2'b00}; // SW
            7'b1100011: cw = {1'b0, 1'b0, 1'b0, 1'b0, 1'b0, 2'b01, 1'b1, 1'b0, 2'b00}; // BR
            7'b1101111: cw = {1'b0, 1'b0, 1'b1, 1'b0, 1'b0, 2'b11, 1'b1, 1'b0, 2'b01}; // JAL
            7'b1100111: cw = {1'b1, 1'b0, 1'b1, 1'b0, 1'b0, 2'b00, 1'b0, 1'b1, 2'b01}; // JALR
            7'b0110111: cw = {1'b0, 1'b0, 1'b1, 1'b0, 1'b0, 2'b11, 1'b0, 1'b0, 2'b10}; // LUI
            7'b0010111: cw = {1'b0, 1'b0, 1'b1, 1'b0, 1'b0, 2'b00, 1'b0, 1'b0, 2'b11}; // AUIPC
            default:    cw = 11'b0;
        endcase
    end
endmodule
