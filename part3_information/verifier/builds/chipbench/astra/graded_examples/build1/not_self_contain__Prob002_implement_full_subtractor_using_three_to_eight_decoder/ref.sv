// Behavioral oracle; see DECISIONS.md for timing and domain assumptions.
module RefModule(
  input wire A,
  input wire B,
  input wire Ci,
  output logic D,
  output logic Co
);
assign D=A^B^Ci; assign Co=(~A & B) | (~A & Ci) | (B & Ci);
endmodule
