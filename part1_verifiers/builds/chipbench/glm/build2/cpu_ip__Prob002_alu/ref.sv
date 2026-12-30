module RefModule(
    input [31:0] SrcA,
    input [31:0] SrcB,
    input [3:0] Operation,
    output logic [31:0] ALUResult
);
    always_comb begin
        unique case (Operation)
            4'h0: ALUResult = SrcA & SrcB;
            4'h1: ALUResult = SrcA | SrcB;
            4'h2: ALUResult = SrcA + SrcB;
            4'h3: ALUResult = SrcA ^ SrcB;
            4'h4: ALUResult = SrcA << SrcB[4:0];
            4'h5: ALUResult = SrcA >> SrcB[4:0];
            4'h6: ALUResult = SrcA - SrcB;
            4'h7: ALUResult = $signed(SrcA) >>> SrcB[4:0];
            4'h8: ALUResult = (SrcA == SrcB);
            4'h9: ALUResult = (SrcA != SrcB);
            4'ha: ALUResult = 32'd1;
            4'hc: ALUResult = ($signed(SrcA) < $signed(SrcB));
            4'hd: ALUResult = ($signed(SrcA) >= $signed(SrcB));
            4'he: ALUResult = (SrcA < SrcB);
            4'hf: ALUResult = (SrcA >= SrcB);
            default: ALUResult = 32'bx;
        endcase
    end
endmodule
