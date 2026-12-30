`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire A,
    input wire B,
    input wire Ci,
    output logic D,
    output logic Co
);
assign D=A^B^Ci; assign Co=({1'b0,A} < ({1'b0,B}+Ci));
endmodule
