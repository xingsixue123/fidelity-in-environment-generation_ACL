`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
 input wire [4-1:0] A_in,
 input wire [4-1:0] B_in,
 input wire C_1,
 output logic [4-1:0] S,
 output logic CO
);
always @* {CO,S}={1'b0,A_in}+{1'b0,B_in}+C_1;
endmodule
