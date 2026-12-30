// Reference behavior derived from prompt.txt and the owner clarifications.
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
always @* begin
 {ALUSrc,MemtoReg,RegWrite,MemRead,MemWrite,ALUOp,Branch,JalrSel,RWSel}=0;
 case(Opcode)
  7'b0000011: begin ALUSrc=1; MemtoReg=1; RegWrite=1; MemRead=1; end
  7'b0100011: begin ALUSrc=1; MemWrite=1; end
  7'b0110011: begin RegWrite=1; ALUOp=2; end
  7'b0010011: begin ALUSrc=1; RegWrite=1; ALUOp=2; end
  7'b1100011: begin Branch=1; ALUOp=1; end
  7'b1101111: begin Branch=1; RegWrite=1; ALUOp=3; RWSel=1; end
  7'b1100111: begin ALUSrc=1; RegWrite=1; JalrSel=1; RWSel=1; end
  7'b0110111: begin RegWrite=1; ALUOp=3; RWSel=2; end
  7'b0010111: begin RegWrite=1; RWSel=3; end
 endcase
end
endmodule
