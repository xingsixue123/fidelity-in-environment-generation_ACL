// Reference model: 1-bit full subtractor. D = A - B - Ci (mod 2), Co = borrow out.
// (The designer's version is built from the provided decoder_38; that module is supplied by the
//  design itself, so it is not defined here.)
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
