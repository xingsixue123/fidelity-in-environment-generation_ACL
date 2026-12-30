`default_nettype wire

// 4-bit adder: {CO, S} = A_in + B_in + C_1 (C_1 = carry into bit 0)
module RefModule (
    input  wire [3:0] A_in,
    input  wire [3:0] B_in,
    input  wire       C_1,
    output wire [3:0] S,
    output wire       CO
);
    wire [3:0] G = A_in & B_in;
    wire [3:0] P = A_in ^ B_in;
    wire [4:0] C;
    assign C[0] = C_1;
    assign C[1] = G[0] | (P[0] & C[0]);
    assign C[2] = G[1] | (P[1] & C[1]);
    assign C[3] = G[2] | (P[2] & C[2]);
    assign C[4] = G[3] | (P[3] & C[3]);
    assign S    = P ^ C[3:0];
    assign CO   = C[4];
endmodule
