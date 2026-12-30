`default_nettype wire

// Full subtractor A - B - Ci: D = difference, Co = borrow out.
// (behavioural reference; deliberately does not define decoder_38, which the candidate provides)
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
