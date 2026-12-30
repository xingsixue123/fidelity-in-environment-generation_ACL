module RefModule(
    input [6:0] Opcode,
    output logic ALUSrc, MemtoReg, RegWrite, MemRead, MemWrite,
    output logic [1:0] ALUOp,
    output logic Branch, JalrSel,
    output logic [1:0] RWSel
);
    always_comb begin
        ALUSrc = (Opcode == 7'h03 || Opcode == 7'h13 || Opcode == 7'h23 || Opcode == 7'h67);
        MemtoReg = (Opcode == 7'h03);
        RegWrite = (Opcode == 7'h03 || Opcode == 7'h13 || Opcode == 7'h33 ||
                    Opcode == 7'h0f || Opcode == 7'h37 || Opcode == 7'h17 || Opcode == 7'h67);
        MemRead = (Opcode == 7'h03);
        MemWrite = (Opcode == 7'h23);
        ALUOp = (Opcode == 7'h03 || Opcode == 7'h23 || Opcode == 7'h17 || Opcode == 7'h67) ? 2'b00 :
                (Opcode == 7'h63) ? 2'b01 :
                (Opcode == 7'h33 || Opcode == 7'h13) ? 2'b10 : 2'b11;
        Branch = (Opcode == 7'h63 || Opcode == 7'h6f);
        JalrSel = (Opcode == 7'h67);
        RWSel = (Opcode == 7'h6f || Opcode == 7'h67) ? 2'b01 :
                (Opcode == 7'h37) ? 2'b10 :
                (Opcode == 7'h17) ? 2'b11 : 2'b00;
    end
endmodule
