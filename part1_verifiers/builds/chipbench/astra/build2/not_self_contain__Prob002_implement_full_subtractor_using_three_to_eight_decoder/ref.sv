`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule(
    input wire A,
    input wire B,
    input wire Ci,
    output reg D,
    output reg Co
);
always @* begin D=A^B^Ci; Co=(!A & B)|(!A & Ci)|(B & Ci); end
endmodule
