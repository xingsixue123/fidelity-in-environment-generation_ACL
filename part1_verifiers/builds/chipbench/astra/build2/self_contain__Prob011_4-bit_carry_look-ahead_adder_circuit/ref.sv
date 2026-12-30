`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule(
    input wire [3:0] A_in,
    input wire [3:0] B_in,
    input wire C_1,
    output reg [3:0] S,
    output reg CO
);
always @* {CO,S}={1'b0,A_in}+{1'b0,B_in}+C_1;
endmodule
