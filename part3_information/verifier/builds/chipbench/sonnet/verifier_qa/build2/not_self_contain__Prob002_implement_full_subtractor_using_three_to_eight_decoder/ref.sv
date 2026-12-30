// Reference: full subtractor built from the PROVIDED 3-to-8 decoder (decoder_38, active-low outputs).
// decoder_38 is supplied by the submission (provided code, same name and ports) and is instantiated here.
module RefModule (
    input  A,
    input  B,
    input  Ci,
    output D,
    output Co
);
    wire y0n, y1n, y2n, y3n, y4n, y5n, y6n, y7n;
    // address {A2,A1,A0} = {A,B,Ci}
    decoder_38 u_dec (
        .E(1'b1), .A0(Ci), .A1(B), .A2(A),
        .Y0n(y0n), .Y1n(y1n), .Y2n(y2n), .Y3n(y3n),
        .Y4n(y4n), .Y5n(y5n), .Y6n(y6n), .Y7n(y7n)
    );
    // difference = A ^ B ^ Ci : minterms 1,2,4,7 ; borrow = ~A&B | ~A&Ci | B&Ci : minterms 1,2,3,7
    assign D  = ~(y1n & y2n & y4n & y7n);
    assign Co = ~(y1n & y2n & y3n & y7n);
endmodule
