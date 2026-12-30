// Behavioral oracle; only externally specified behavior is modeled.
module RefModule(
    input wire [7:0] A,
    output logic [15:0] B);
assign B = A * 16'd251;
endmodule
