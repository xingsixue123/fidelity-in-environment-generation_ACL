`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
 input wire [8-1:0] A,
 output logic [16-1:0] B
);
always @* B=A*16'd251;
endmodule
