// Reference: full subtractor built from the provided decoder_38 (which the
// submission must define, as instructed by the prompt).
module RefModule (
    input  A,
    input  B,
    input  Ci,
    output D,
    output Co
);
    wire y0, y1, y2, y3, y4, y5, y6, y7;
    // {A2,A1,A0} = {A,B,Ci}
    decoder_38 u_dec (
        .E(1'b1), .A0(Ci), .A1(B), .A2(A),
        .Y0n(y0), .Y1n(y1), .Y2n(y2), .Y3n(y3),
        .Y4n(y4), .Y5n(y5), .Y6n(y6), .Y7n(y7)
    );
    // D  = A ^ B ^ Ci          : minterms 1,2,4,7
    // Co = ~A&B | ~A&Ci | B&Ci : minterms 1,2,3,7
    assign D  = ~(y1 & y2 & y4 & y7);
    assign Co = ~(y1 & y2 & y3 & y7);
endmodule
