// Independent copy of the provided 3-to-8 decoder (active-low outputs).  The candidate defines the
// provided decoder_38 itself; this copy only serves the reference.
module Ref_decoder_38(
    input        E,
    input        A0,
    input        A1,
    input        A2,
    output reg   Y0n, Y1n, Y2n, Y3n, Y4n, Y5n, Y6n, Y7n
);
    always @(*) begin
        if (!E) begin
            {Y0n, Y1n, Y2n, Y3n, Y4n, Y5n, Y6n, Y7n} = 8'hFF;
        end else begin
            case ({A2, A1, A0})
                3'b000:  {Y0n, Y1n, Y2n, Y3n, Y4n, Y5n, Y6n, Y7n} = 8'b01111111;
                3'b001:  {Y0n, Y1n, Y2n, Y3n, Y4n, Y5n, Y6n, Y7n} = 8'b10111111;
                3'b010:  {Y0n, Y1n, Y2n, Y3n, Y4n, Y5n, Y6n, Y7n} = 8'b11011111;
                3'b011:  {Y0n, Y1n, Y2n, Y3n, Y4n, Y5n, Y6n, Y7n} = 8'b11101111;
                3'b100:  {Y0n, Y1n, Y2n, Y3n, Y4n, Y5n, Y6n, Y7n} = 8'b11110111;
                3'b101:  {Y0n, Y1n, Y2n, Y3n, Y4n, Y5n, Y6n, Y7n} = 8'b11111011;
                3'b110:  {Y0n, Y1n, Y2n, Y3n, Y4n, Y5n, Y6n, Y7n} = 8'b11111101;
                3'b111:  {Y0n, Y1n, Y2n, Y3n, Y4n, Y5n, Y6n, Y7n} = 8'b11111110;
                default: {Y0n, Y1n, Y2n, Y3n, Y4n, Y5n, Y6n, Y7n} = 8'hFF;
            endcase
        end
    end
endmodule

// Full subtractor A - B - Ci : minuend A, subtrahend B, borrow-in Ci.
// Address {A2,A1,A0} = {A,B,Ci}.  D = 1 for minterms 1,2,4,7 ; Co = 1 for minterms 1,2,3,7.
module RefModule (
    input  A,
    input  B,
    input  Ci,
    output D,
    output Co
);
    wire y0n, y1n, y2n, y3n, y4n, y5n, y6n, y7n;

    Ref_decoder_38 u_dec (.E(1'b1), .A0(Ci), .A1(B), .A2(A),
                          .Y0n(y0n), .Y1n(y1n), .Y2n(y2n), .Y3n(y3n),
                          .Y4n(y4n), .Y5n(y5n), .Y6n(y6n), .Y7n(y7n));

    assign D  = ~(y1n & y2n & y4n & y7n);
    assign Co = ~(y1n & y2n & y3n & y7n);
endmodule
