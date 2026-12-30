module RefModule(input logic [31:0] SrcA, SrcB, input logic [3:0] Operation, output logic [31:0] ALUResult);
    always_comb begin
        case (Operation)
            4'h0: ALUResult = SrcA & SrcB;
            4'h1: ALUResult = SrcA | SrcB;
            4'h2: ALUResult = SrcA + SrcB;
            4'h3: ALUResult = SrcA ^ SrcB;
            4'h4: ALUResult = SrcA << SrcB[4:0];
            4'h5: ALUResult = SrcA >> SrcB[4:0];
            4'h6: ALUResult = SrcA - SrcB;
            4'h7: ALUResult = $unsigned($signed(SrcA) >>> SrcB[4:0]);
            4'h8: ALUResult = {31'b0, SrcA == SrcB};
            4'h9: ALUResult = {31'b0, SrcA != SrcB};
            4'ha: ALUResult = 32'd1;
            4'hc: ALUResult = {31'b0, $signed(SrcA) < $signed(SrcB)};
            4'hd: ALUResult = {31'b0, $signed(SrcA) >= $signed(SrcB)};
            4'he: ALUResult = {31'b0, SrcA < SrcB};
            4'hf: ALUResult = {31'b0, SrcA >= SrcB};
            default: ALUResult = 32'd0;
        endcase
    end
endmodule
