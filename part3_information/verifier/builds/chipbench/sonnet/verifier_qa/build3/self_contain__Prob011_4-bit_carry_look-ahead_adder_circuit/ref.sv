module RefModule (
    input  [3:0] A_in,
    input  [3:0] B_in,
    input        C_1,
    output [3:0] S,
    output       CO
);
    // 4-bit adder with carry-in C_1: {CO, S} = A_in + B_in + C_1
    // (a carry look-ahead adder computes exactly this function)
    wire [4:0] sum = {1'b0, A_in} + {1'b0, B_in} + {4'b0, C_1};
    assign S  = sum[3:0];
    assign CO = sum[4];
endmodule
