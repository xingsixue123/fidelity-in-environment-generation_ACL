module RefModule (
    input  [3:0] A_in,
    input  [3:0] B_in,
    input        C_1,
    output [3:0] S,
    output       CO
);
    // 4-bit adder with carry in; CO is the carry out of bit 3
    wire [4:0] sum5 = {1'b0, A_in} + {1'b0, B_in} + {4'b0, C_1};
    assign S  = sum5[3:0];
    assign CO = sum5[4];
endmodule
