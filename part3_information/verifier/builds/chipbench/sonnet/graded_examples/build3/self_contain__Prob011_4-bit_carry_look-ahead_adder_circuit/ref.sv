// Reference model: 4-bit carry look-ahead adder (gate-level).
//   G_i = A_i & B_i, P_i = A_i ^ B_i, S_i = P_i ^ C_(i-1), C_i = G_i | (P_i & C_(i-1)), C_(-1) = C_1
module RefModule (
    input  [3:0] A_in,
    input  [3:0] B_in,
    input        C_1,
    output [3:0] S,
    output       CO
);
    wire [3:0] G, P;
    wire [3:0] PC;     // P_i & C_(i-1)
    wire [3:0] C;      // C[i] = carry out of bit i

    and g0 (G[0], A_in[0], B_in[0]);
    and g1 (G[1], A_in[1], B_in[1]);
    and g2 (G[2], A_in[2], B_in[2]);
    and g3 (G[3], A_in[3], B_in[3]);
    xor p0 (P[0], A_in[0], B_in[0]);
    xor p1 (P[1], A_in[1], B_in[1]);
    xor p2 (P[2], A_in[2], B_in[2]);
    xor p3 (P[3], A_in[3], B_in[3]);

    xor s0 (S[0], P[0], C_1);
    xor s1 (S[1], P[1], C[0]);
    xor s2 (S[2], P[2], C[1]);
    xor s3 (S[3], P[3], C[2]);

    and pc0 (PC[0], P[0], C_1);
    and pc1 (PC[1], P[1], C[0]);
    and pc2 (PC[2], P[2], C[1]);
    and pc3 (PC[3], P[3], C[2]);

    or c0 (C[0], G[0], PC[0]);
    or c1 (C[1], G[1], PC[1]);
    or c2 (C[2], G[2], PC[2]);
    or c3 (C[3], G[3], PC[3]);

    assign CO = C[3];
endmodule
