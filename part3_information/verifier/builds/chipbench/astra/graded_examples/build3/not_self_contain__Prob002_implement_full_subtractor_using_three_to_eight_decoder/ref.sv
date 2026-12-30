`timescale 1ns/1ps
// Behavioral oracle; all values are compared after event-queue settling.
module RefModule(
    input wire A,
    input wire B,
    input wire Ci,
    output logic D,
    output logic Co
);
always @* begin D=A^B^Ci; Co=({1'b0,A} < ({1'b0,B}+{1'b0,Ci})); end
endmodule
