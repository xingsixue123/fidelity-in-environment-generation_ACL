`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: 1-bit full subtractor A - B - Ci.
// (The candidate includes the provided decoder_38 module itself, so it is not defined here.)
module RefModule (
    input  A,
    input  B,
    input  Ci,
    output D,
    output Co
);
    assign D  = A ^ B ^ Ci;
    assign Co = (~A & B) | (~A & Ci) | (B & Ci);
endmodule
