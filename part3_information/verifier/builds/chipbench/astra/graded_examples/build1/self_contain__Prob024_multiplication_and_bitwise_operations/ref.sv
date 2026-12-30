// Behavioral oracle; see DECISIONS.md for timing and domain assumptions.
module RefModule(
  input wire [7:0] A,
  output logic [15:0] B
);
assign B={8'b0,A} * 16'd251;
endmodule
