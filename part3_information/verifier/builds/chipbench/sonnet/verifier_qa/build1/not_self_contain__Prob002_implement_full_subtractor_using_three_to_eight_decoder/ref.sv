// Full subtractor built from the provided 3-to-8 decoder (decoder_38, supplied by the submission) and gates.
// Decoder address {A2,A1,A0} = {A,B,Ci}; outputs are active low.
//   D  = 1 for minterms 1,2,4,7      Co = 1 for minterms 1,2,3,7
module RefModule (
    input  A,
    input  B,
    input  Ci,
    output D,
    output Co
);
    wire Y0n, Y1n, Y2n, Y3n, Y4n, Y5n, Y6n, Y7n;

    decoder_38 u_dec (
        .E  (1'b1),
        .A0 (Ci),
        .A1 (B),
        .A2 (A),
        .Y0n(Y0n), .Y1n(Y1n), .Y2n(Y2n), .Y3n(Y3n),
        .Y4n(Y4n), .Y5n(Y5n), .Y6n(Y6n), .Y7n(Y7n)
    );

    assign D  = ~(Y1n & Y2n & Y4n & Y7n);
    assign Co = ~(Y1n & Y2n & Y3n & Y7n);
endmodule
