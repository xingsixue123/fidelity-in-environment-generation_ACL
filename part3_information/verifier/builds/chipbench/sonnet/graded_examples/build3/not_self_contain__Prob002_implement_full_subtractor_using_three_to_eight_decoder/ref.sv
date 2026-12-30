// Reference for the full subtractor: D = A - B - Ci (difference bit), Co = borrow out.
// Written behaviourally (no dependence on the candidate's decoder_38).
module RefModule(
  input  A,
  input  B,
  input  Ci,
  output D,
  output Co
);
  assign D  = A ^ B ^ Ci;
  assign Co = (~A & B) | (~A & Ci) | (B & Ci);
endmodule
