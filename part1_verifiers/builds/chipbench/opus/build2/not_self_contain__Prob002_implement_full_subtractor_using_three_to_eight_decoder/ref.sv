`timescale 1 ps/1 ps
// Reference: 1-bit full subtractor  A - B - Ci = D (difference), Co (borrow out).
module RefModule (
    input  wire A,
    input  wire B,
    input  wire Ci,
    output wire D,
    output wire Co
);
    assign D  = A ^ B ^ Ci;
    assign Co = (~A & B) | (~A & Ci) | (B & Ci);
endmodule
