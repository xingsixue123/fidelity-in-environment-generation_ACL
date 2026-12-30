// Reference model: combinational 32-bit ALU. Operation 4'b1011 is not defined by the
// specification, so its result is X (don't care).
module RefModule (
    input  [31:0] SrcA,
    input  [31:0] SrcB,
    input  [3:0]  Operation,
    output reg [31:0] ALUResult
);
    wire signed [31:0] sa = SrcA;
    wire signed [31:0] sb = SrcB;
    wire [4:0] sh = SrcB[4:0];
    always @* begin
        case (Operation)
            4'b0000: ALUResult = SrcA & SrcB;
            4'b0001: ALUResult = SrcA | SrcB;
            4'b0010: ALUResult = SrcA + SrcB;
            4'b0011: ALUResult = SrcA ^ SrcB;
            4'b0100: ALUResult = SrcA << sh;
            4'b0101: ALUResult = SrcA >> sh;
            4'b0110: ALUResult = SrcA - SrcB;
            4'b0111: ALUResult = sa >>> sh;
            4'b1000: ALUResult = (SrcA == SrcB) ? 32'd1 : 32'd0;
            4'b1001: ALUResult = (SrcA != SrcB) ? 32'd1 : 32'd0;
            4'b1010: ALUResult = 32'd1;
            4'b1100: ALUResult = (sa <  sb) ? 32'd1 : 32'd0;
            4'b1101: ALUResult = (sa >= sb) ? 32'd1 : 32'd0;
            4'b1110: ALUResult = (SrcA <  SrcB) ? 32'd1 : 32'd0;
            4'b1111: ALUResult = (SrcA >= SrcB) ? 32'd1 : 32'd0;
            default: ALUResult = 32'bx;
        endcase
    end
endmodule
