module RefModule(input [6:0] Opcode, output logic ALUSrc, output logic MemtoReg, output logic RegWrite, output logic MemRead, output logic MemWrite, output logic [1:0] ALUOp, output logic Branch, output logic JalrSel, output logic [1:0] RWSel);
reg [10:0] ctrl;always @* begin ctrl=0;case(Opcode)
7'b0000011: ctrl={1'b1,1'b1,1'b1,1'b1,1'b0,2'b00,1'b0,1'b0,2'b00};
7'b0100011: ctrl={1'b1,1'b0,1'b0,1'b0,1'b1,2'b00,1'b0,1'b0,2'b00};
7'b0010011: ctrl={1'b1,1'b0,1'b1,1'b0,1'b0,2'b10,1'b0,1'b0,2'b00};
7'b0110011: ctrl={1'b0,1'b0,1'b1,1'b0,1'b0,2'b10,1'b0,1'b0,2'b00};
7'b1100011: ctrl={1'b0,1'b0,1'b0,1'b0,1'b0,2'b01,1'b1,1'b0,2'b00};
7'b1101111: ctrl={1'b0,1'b0,1'b1,1'b0,1'b0,2'b11,1'b1,1'b0,2'b01};
7'b1100111: ctrl={1'b1,1'b0,1'b1,1'b0,1'b0,2'b00,1'b0,1'b1,2'b01};
7'b0110111: ctrl={1'b0,1'b0,1'b1,1'b0,1'b0,2'b11,1'b0,1'b0,2'b10};
7'b0010111: ctrl={1'b0,1'b0,1'b1,1'b0,1'b0,2'b00,1'b0,1'b0,2'b11};
endcase end assign {ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel}=ctrl;
endmodule
