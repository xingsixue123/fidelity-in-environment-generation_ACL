`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule(
    input wire [7:0] A,
    output reg [15:0] B
);
always @* B={8'b0,A}*16'd251;
endmodule
