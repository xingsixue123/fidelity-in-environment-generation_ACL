module RefModule(input [31:0] SrcA, SrcB, input [3:0] Operation,
                 output reg [31:0] ALUResult);
  always @(*) begin
    case (Operation)
      4'd0:  ALUResult = SrcA & SrcB;
      4'd1:  ALUResult = SrcA | SrcB;
      4'd2:  ALUResult = SrcA + SrcB;
      4'd3:  ALUResult = SrcA ^ SrcB;
      4'd4:  ALUResult = SrcA << SrcB[4:0];
      4'd5:  ALUResult = SrcA >> SrcB[4:0];
      4'd6:  ALUResult = SrcA - SrcB;
      4'd7:  ALUResult = $signed(SrcA) >>> SrcB[4:0];
      4'd8:  ALUResult = (SrcA == SrcB) ? 32'd1 : 32'd0;
      4'd9:  ALUResult = (SrcA != SrcB) ? 32'd1 : 32'd0;
      4'd10: ALUResult = 32'd1;
      4'd12: ALUResult = ($signed(SrcA) < $signed(SrcB)) ? 32'd1 : 32'd0;
      4'd13: ALUResult = ($signed(SrcA) >= $signed(SrcB)) ? 32'd1 : 32'd0;
      4'd14: ALUResult = (SrcA < SrcB) ? 32'd1 : 32'd0;
      4'd15: ALUResult = (SrcA >= SrcB) ? 32'd1 : 32'd0;
      default: ALUResult = 32'd0;
    endcase
  end
endmodule
