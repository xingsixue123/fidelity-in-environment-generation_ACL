module RefModule (
  input A,
  input B,
  input Ci,
  output D,
  output Co
);
  assign D  = A ^ B ^ Ci;
  assign Co = (~A & B) | (~(A ^ B) & Ci);
endmodule
