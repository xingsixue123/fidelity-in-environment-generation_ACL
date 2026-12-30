module RefModule (
    input  wire A,
    input  wire B,
    input  wire Ci,
    output wire D,
    output wire Co
);
    wire y0n, y1n, y2n, y3n, y4n, y5n, y6n, y7n;
    decoder_38 u_dec (
        .E(1'b1), .A0(Ci), .A1(B), .A2(A),
        .Y0n(y0n), .Y1n(y1n), .Y2n(y2n), .Y3n(y3n),
        .Y4n(y4n), .Y5n(y5n), .Y6n(y6n), .Y7n(y7n)
    );
    assign D  = (~y1n) | (~y2n) | (~y4n) | (~y7n);
    assign Co = (~y1n) | (~y2n) | (~y3n) | (~y7n);
endmodule
