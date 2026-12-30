// Reference: 4-bit adder S = A_in + B_in + C_1, CO = carry out (function of the CLA).
module RefModule (
    input  [3:0] A_in,
    input  [3:0] B_in,
    input        C_1,
    output [3:0] S,
    output       CO
);
    assign {CO, S} = A_in + B_in + C_1;
endmodule
