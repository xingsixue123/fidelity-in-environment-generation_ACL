// Reference: 1-bit full subtractor  D = A - B - Ci (difference), Co = borrow out.
// (The designer's version must contain and use decoder_38; the reference only models the function.)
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
