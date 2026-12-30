`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: 4-bit adder with carry in (S = A + B + C_1, CO = carry out).
module RefModule (
    input  wire [3:0] A_in,
    input  wire [3:0] B_in,
    input  wire       C_1,
    output wire [3:0] S,
    output wire       CO
);
    assign {CO, S} = A_in + B_in + C_1;
endmodule
