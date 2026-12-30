module RefModule (
    input  [3:0] A_in,
    input  [3:0] B_in,
    input        C_1,
    output [3:0] S,
    output       CO
);

    wire [3:0] G, P;
    wire c0, c1, c2, c3;

    xor u_p0 (P[0], A_in[0], B_in[0]);
    xor u_p1 (P[1], A_in[1], B_in[1]);
    xor u_p2 (P[2], A_in[2], B_in[2]);
    xor u_p3 (P[3], A_in[3], B_in[3]);

    and u_g0 (G[0], A_in[0], B_in[0]);
    and u_g1 (G[1], A_in[1], B_in[1]);
    and u_g2 (G[2], A_in[2], B_in[2]);
    and u_g3 (G[3], A_in[3], B_in[3]);

    wire p0c;
    and u_pc0 (p0c, P[0], C_1);
    or  u_c0  (c0, G[0], p0c);

    wire p1c;
    and u_pc1 (p1c, P[1], c0);
    or  u_c1  (c1, G[1], p1c);

    wire p2c;
    and u_pc2 (p2c, P[2], c1);
    or  u_c2  (c2, G[2], p2c);

    wire p3c;
    and u_pc3 (p3c, P[3], c2);
    or  u_c3  (c3, G[3], p3c);

    xor u_s0 (S[0], P[0], C_1);
    xor u_s1 (S[1], P[1], c0);
    xor u_s2 (S[2], P[2], c1);
    xor u_s3 (S[3], P[3], c2);

    assign CO = c3;

endmodule
