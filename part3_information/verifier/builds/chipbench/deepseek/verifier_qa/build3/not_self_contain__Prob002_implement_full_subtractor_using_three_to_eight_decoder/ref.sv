`timescale 1ns/1ps

module RefModule(
    input A,
    input B,
    input Ci,
    output D,
    output Co
);
    wire [7:0] decoder_y;

    decoder_38 dec(.E(1'b1), .A0(A), .A1(B), .A2(Ci),
        .Y0n(decoder_y[0]), .Y1n(decoder_y[1]), .Y2n(decoder_y[2]), .Y3n(decoder_y[3]),
        .Y4n(decoder_y[4]), .Y5n(decoder_y[5]), .Y6n(decoder_y[6]), .Y7n(decoder_y[7]));

    assign D = A ^ B ^ Ci;
    assign Co = (~A & B) | (~(A ^ B) & Ci);
endmodule
