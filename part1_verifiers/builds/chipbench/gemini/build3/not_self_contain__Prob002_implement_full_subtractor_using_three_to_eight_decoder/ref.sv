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
