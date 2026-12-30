`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
 input wire A,
 input wire B,
 input wire Ci,
 output logic D,
 output logic Co
);
always @* {Co,D}={1'b0,A}-{1'b0,B}-Ci;
endmodule
