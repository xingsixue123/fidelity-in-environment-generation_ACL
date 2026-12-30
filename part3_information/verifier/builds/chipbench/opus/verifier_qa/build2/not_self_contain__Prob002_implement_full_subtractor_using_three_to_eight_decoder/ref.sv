`default_nettype wire
module RefModule (
    input  A,
    input  B,
    input  Ci,
    output D,
    output Co
);
    // The provided decoder_38 must be part of the submission; it is instantiated here
    // so that a submission without it (or with different ports) does not compile.
    wire y0, y1, y2, y3, y4, y5, y6, y7;
    decoder_38 ref_dec_presence (
        .E(1'b1), .A0(Ci), .A1(B), .A2(A),
        .Y0n(y0), .Y1n(y1), .Y2n(y2), .Y3n(y3), .Y4n(y4), .Y5n(y5), .Y6n(y6), .Y7n(y7));

    // full subtractor: A - B - Ci
    assign D  = A ^ B ^ Ci;
    assign Co = (~A & B) | (~A & Ci) | (B & Ci);
endmodule
