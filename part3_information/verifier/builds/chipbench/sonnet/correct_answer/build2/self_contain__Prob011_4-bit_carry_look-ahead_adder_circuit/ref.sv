// Reference model: 4-bit adder with carry-in (behavioural sum; the CLA equations give the same function).
module RefModule (
    input  [3:0] A_in,
    input  [3:0] B_in,
    input        C_1,
    output [3:0] S,
    output       CO
);
    assign {CO, S} = {1'b0, A_in} + {1'b0, B_in} + {4'b0000, C_1};
endmodule
