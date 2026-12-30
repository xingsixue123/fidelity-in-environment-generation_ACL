// 4-bit carry look-ahead adder, gate-level (AND / OR / XOR primitives only)
module RefModule (
    input  wire [3:0] A_in,
    input  wire [3:0] B_in,
    input  wire       C_1,
    output wire [3:0] S,
    output wire       CO
);
    wire [3:0] G, P;          // generate / propagate
    wire       c1, c2, c3;    // internal carries
    wire       t0, t1, t2, t3;

    // G_i = A_i AND B_i ; P_i = A_i XOR B_i
    and g0 (G[0], A_in[0], B_in[0]);
    and g1 (G[1], A_in[1], B_in[1]);
    and g2 (G[2], A_in[2], B_in[2]);
    and g3 (G[3], A_in[3], B_in[3]);
    xor p0 (P[0], A_in[0], B_in[0]);
    xor p1 (P[1], A_in[1], B_in[1]);
    xor p2 (P[2], A_in[2], B_in[2]);
    xor p3 (P[3], A_in[3], B_in[3]);

    // C_i = G_i OR (P_i AND C_(i-1))
    and a0 (t0, P[0], C_1);
    or  o0 (c1, G[0], t0);
    and a1 (t1, P[1], c1);
    or  o1 (c2, G[1], t1);
    and a2 (t2, P[2], c2);
    or  o2 (c3, G[2], t2);
    and a3 (t3, P[3], c3);
    or  o3 (CO, G[3], t3);

    // S_i = P_i XOR C_(i-1)
    xor s0 (S[0], P[0], C_1);
    xor s1 (S[1], P[1], c1);
    xor s2 (S[2], P[2], c2);
    xor s3 (S[3], P[3], c3);
endmodule
