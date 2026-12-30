`timescale 1ns/1ps
// Behavioral oracle; all values are compared after event-queue settling.
module RefModule(
    input wire [7:0] A,
    output logic [15:0] B
);
always @* B={8'b0,A}*16'd251;
endmodule
