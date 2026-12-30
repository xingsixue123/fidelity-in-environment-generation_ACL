module RefModule (
  input A, B, Ci,
  output D, Co
);
  assign D  = A ^ B ^ Ci;
  assign Co = (~A & B) | (~A & Ci) | (B & Ci);
endmodule
