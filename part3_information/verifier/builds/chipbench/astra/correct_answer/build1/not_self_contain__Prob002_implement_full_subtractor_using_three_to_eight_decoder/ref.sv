// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input A,
    input B,
    input Ci,
    output reg D,
    output reg Co
);
always @* {Co,D}={1'b0,A}-{1'b0,B}-Ci;
endmodule
