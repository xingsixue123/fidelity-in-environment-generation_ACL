// Behavioral oracle; only externally specified behavior is modeled.
module RefModule(
    input wire [6:0] Opcode,
    output logic ALUSrc,
    output logic MemtoReg,
    output logic RegWrite,
    output logic MemRead,
    output logic MemWrite,
    output logic [1:0] ALUOp,
    output logic Branch,
    output logic JalrSel,
    output logic [1:0] RWSel);
assign ALUSrc=(Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h13 || Opcode==7'h67);
assign MemtoReg=(Opcode==7'h03); assign MemRead=MemtoReg; assign MemWrite=(Opcode==7'h23);
assign RegWrite=(Opcode==7'h33 || Opcode==7'h13 || Opcode==7'h03 || Opcode==7'h6f || Opcode==7'h67 || Opcode==7'h37 || Opcode==7'h17);
assign ALUOp=(Opcode==7'h63) ? 1 : (Opcode==7'h33 || Opcode==7'h13) ? 2 : (Opcode==7'h6f || Opcode==7'h37) ? 3 : 0;
assign Branch=(Opcode==7'h63 || Opcode==7'h6f); assign JalrSel=(Opcode==7'h67);
assign RWSel=(Opcode==7'h6f || Opcode==7'h67) ? 1 : Opcode==7'h37 ? 2 : Opcode==7'h17 ? 3 : 0;
endmodule
