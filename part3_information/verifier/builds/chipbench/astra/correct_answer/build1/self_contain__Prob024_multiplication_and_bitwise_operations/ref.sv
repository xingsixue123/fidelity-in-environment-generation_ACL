// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input [7:0] A,
    output reg [15:0] B
);
always @* B=A*16'd251;
endmodule
