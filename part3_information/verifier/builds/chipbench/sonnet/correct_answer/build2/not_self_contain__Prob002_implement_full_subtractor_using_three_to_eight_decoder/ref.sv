// Reference model: full subtractor A - B - Ci  (D = difference bit, Co = borrow out). Behavioural; no decoder needed here.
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
