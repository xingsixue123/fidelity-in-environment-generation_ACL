module RefModule(Opcode,ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel);
input [6:0] Opcode;
output ALUSrc;output MemtoReg;output RegWrite;output MemRead;output MemWrite;output [1:0] ALUOp;output Branch;output JalrSel;output [1:0] RWSel;
reg ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,Branch,JalrSel; reg [1:0] ALUOp,RWSel; always @* begin {ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel}=0; case(Opcode) 7'b0000011: begin ALUSrc=1; MemtoReg=1; RegWrite=1; MemRead=1; end 7'b0100011: begin ALUSrc=1; MemWrite=1; end 7'b0110011: begin RegWrite=1; ALUOp=2; end 7'b0010011: begin ALUSrc=1; RegWrite=1; ALUOp=2; end 7'b1100011: begin Branch=1; ALUOp=1; end 7'b1101111: begin RegWrite=1; Branch=1; ALUOp=3; RWSel=1; end 7'b1100111: begin ALUSrc=1; RegWrite=1; JalrSel=1; RWSel=1; end 7'b0110111: begin RegWrite=1; ALUOp=3; RWSel=2; end 7'b0010111: begin RegWrite=1; RWSel=3; end endcase end
endmodule
