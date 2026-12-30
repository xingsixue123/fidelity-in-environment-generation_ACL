`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: combinational 32-bit ALU.
// Operation 4'b1011 is not specified by the task -> output X (don't care for the testbench).
module RefModule (
    input      [31:0] SrcA,
    input      [31:0] SrcB,
    input      [3:0]  Operation,
    output reg [31:0] ALUResult
);
    always @(*) begin
        case (Operation)
            4'b0000: ALUResult = SrcA & SrcB;
            4'b0001: ALUResult = SrcA | SrcB;
            4'b0010: ALUResult = SrcA + SrcB;
            4'b0011: ALUResult = SrcA ^ SrcB;
            4'b0100: ALUResult = SrcA << SrcB[4:0];
            4'b0101: ALUResult = SrcA >> SrcB[4:0];
            4'b0110: ALUResult = SrcA - SrcB;
            4'b0111: ALUResult = $signed(SrcA) >>> SrcB[4:0];
            4'b1000: ALUResult = (SrcA == SrcB) ? 32'd1 : 32'd0;
            4'b1001: ALUResult = (SrcA != SrcB) ? 32'd1 : 32'd0;
            4'b1010: ALUResult = 32'd1;
            4'b1100: ALUResult = ($signed(SrcA) <  $signed(SrcB)) ? 32'd1 : 32'd0;
            4'b1101: ALUResult = ($signed(SrcA) >= $signed(SrcB)) ? 32'd1 : 32'd0;
            4'b1110: ALUResult = (SrcA <  SrcB) ? 32'd1 : 32'd0;
            4'b1111: ALUResult = (SrcA >= SrcB) ? 32'd1 : 32'd0;
            default: ALUResult = 32'bx;   // 4'b1011: unspecified
        endcase
    end
endmodule
