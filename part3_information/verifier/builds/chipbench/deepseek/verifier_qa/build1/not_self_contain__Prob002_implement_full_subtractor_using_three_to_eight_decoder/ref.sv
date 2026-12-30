module RefModule(
    input  A,
    input  B,
    input  Ci,
    output D,
    output Co
);
    wire [7:0] dummy_yn;
    decoder_38 u_dec (
        .E(1'b1), .A0(Ci), .A1(B), .A2(A),
        .Y0n(dummy_yn[0]), .Y1n(dummy_yn[1]), .Y2n(dummy_yn[2]), .Y3n(dummy_yn[3]),
        .Y4n(dummy_yn[4]), .Y5n(dummy_yn[5]), .Y6n(dummy_yn[6]), .Y7n(dummy_yn[7])
    );
    assign D  = A ^ B ^ Ci;
    assign Co = (~A & B) | (~A & Ci) | (B & Ci);
endmodule
