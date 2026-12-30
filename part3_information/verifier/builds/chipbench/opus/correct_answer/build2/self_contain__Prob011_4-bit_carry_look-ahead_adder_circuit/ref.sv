module RefModule (
    input  wire [3:0] A_in,
    input  wire [3:0] B_in,
    input  wire       C_1,
    output wire [3:0] S,
    output wire       CO
);
    wire [4:0] sum = {1'b0, A_in} + {1'b0, B_in} + {4'b0, C_1};
    assign S  = sum[3:0];
    assign CO = sum[4];
endmodule
