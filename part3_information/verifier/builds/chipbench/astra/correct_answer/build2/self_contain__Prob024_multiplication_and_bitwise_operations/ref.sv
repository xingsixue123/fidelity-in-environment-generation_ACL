`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire [7:0] A,
    output logic [15:0] B
);
assign B = A * 16'd251;
endmodule
