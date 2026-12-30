module RefModule (
    input  wire [3:0] A_in,
    input  wire [3:0] B_in,
    input  wire       C_1,
    output wire [3:0] S,
    output wire       CO
);

    wire [3:0] G;
    wire [3:0] P;
    wire c1;
    wire c2;
    wire c3;

    and u_g0 (G[0], A_in[0], B_in[0]);
    and u_g1 (G[1], A_in[1], B_in[1]);
    and u_g2 (G[2], A_in[2], B_in[2]);
    and u_g3 (G[3], A_in[3], B_in[3]);

    xor u_p0 (P[0], A_in[0], B_in[0]);
    xor u_p1 (P[1], A_in[1], B_in[1]);
    xor u_p2 (P[2], A_in[2], B_in[2]);
    xor u_p3 (P[3], A_in[3], B_in[3]);

    wire p0_c0;
    and u_c1_a (p0_c0, P[0], C_1);
    or  u_c1_o (c1, G[0], p0_c0);

    wire p1_g0, p1_p0_c0;
    and u_c2_a1 (p1_g0, P[1], G[0]);
    and u_c2_a2 (p1_p0_c0, P[1], P[0], C_1);
    or  u_c2_o  (c2, G[1], p1_g0, p1_p0_c0);

    wire p2_g1, p2_p1_g0, p2_p1_p0_c0;
    and u_c3_a1 (p2_g1, P[2], G[1]);
    and u_c3_a2 (p2_p1_g0, P[2], P[1], G[0]);
    and u_c3_a3 (p2_p1_p0_c0, P[2], P[1], P[0], C_1);
    or  u_c3_o  (c3, G[2], p2_g1, p2_p1_g0, p2_p1_p0_c0);

    wire p3_g2, p3_p2_g1, p3_p2_p1_g0, p3_p2_p1_p0_c0;
    and u_c4_a1 (p3_g2, P[3], G[2]);
    and u_c4_a2 (p3_p2_g1, P[3], P[2], G[1]);
    and u_c4_a3 (p3_p2_p1_g0, P[3], P[2], P[1], G[0]);
    and u_c4_a4 (p3_p2_p1_p0_c0, P[3], P[2], P[1], P[0], C_1);
    or  u_c4_o  (CO, G[3], p3_g2, p3_p2_g1, p3_p2_p1_g0, p3_p2_p1_p0_c0);

    xor u_s0 (S[0], P[0], C_1);
    xor u_s1 (S[1], P[1], c1);
    xor u_s2 (S[2], P[2], c2);
    xor u_s3 (S[3], P[3], c3);

endmodule
