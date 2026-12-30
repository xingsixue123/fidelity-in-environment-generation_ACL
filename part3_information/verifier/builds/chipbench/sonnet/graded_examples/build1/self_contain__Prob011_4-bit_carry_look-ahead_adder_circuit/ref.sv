`timescale 1ns/1ps
`default_nettype wire
module RefModule (
    input  [3:0] A_in,
    input  [3:0] B_in,
    input        C_1,
    output [3:0] S,
    output       CO
);
    // carry look-ahead adder, gate-level: G_i = A_i & B_i, P_i = A_i ^ B_i,
    // S_i = P_i ^ C_(i-1), C_i = G_i | (P_i & C_(i-1)),  C_(-1) = C_1 (carry-in), CO = C_3
    wire [3:0] G, P, PC;
    wire [3:-1] C;
    assign C[-1] = C_1;
    genvar i;
    generate
        for (i = 0; i < 4; i = i + 1) begin : bit_i
            and (G[i],  A_in[i], B_in[i]);
            xor (P[i],  A_in[i], B_in[i]);
            xor (S[i],  P[i],    C[i-1]);
            and (PC[i], P[i],    C[i-1]);
            or  (C[i],  G[i],    PC[i]);
        end
    endgenerate
    assign CO = C[3];
endmodule
