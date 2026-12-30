// Reference: full subtractor built on the provided decoder_38 (supplied by the submission).
// D = A ^ B ^ Ci (minterms 1,2,4,7), Co = borrow (minterms 1,2,3,7) with {A2,A1,A0} = {A,B,Ci}.
module RefModule (
    input  A,
    input  B,
    input  Ci,
    output D,
    output Co
);
    wire Y0n, Y1n, Y2n, Y3n, Y4n, Y5n, Y6n, Y7n;
    decoder_38 u_dec (
        .E(1'b1), .A0(Ci), .A1(B), .A2(A),
        .Y0n(Y0n), .Y1n(Y1n), .Y2n(Y2n), .Y3n(Y3n), .Y4n(Y4n), .Y5n(Y5n), .Y6n(Y6n), .Y7n(Y7n)
    );
    assign D  = ~(Y1n & Y2n & Y4n & Y7n);
    assign Co = ~(Y1n & Y2n & Y3n & Y7n);
endmodule
