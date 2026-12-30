`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire [3:0] A_in,
    input wire [3:0] B_in,
    input wire C_1,
    output logic [3:0] S,
    output logic CO
);
assign {CO,S} = {1'b0,A_in}+{1'b0,B_in}+C_1;
endmodule
