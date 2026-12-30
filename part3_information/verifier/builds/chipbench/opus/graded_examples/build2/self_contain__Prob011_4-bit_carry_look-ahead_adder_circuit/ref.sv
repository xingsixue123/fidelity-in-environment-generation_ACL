module RefModule (
    input  [3:0] A_in,
    input  [3:0] B_in,
    input        C_1,
    output [3:0] S,
    output       CO
);
    // 4-bit carry look-ahead adder: G_i = A_i & B_i, P_i = A_i ^ B_i,
    // S_i = P_i ^ C_(i-1), C_i = G_i | (P_i & C_(i-1)), C_(-1) = C_1, CO = C_3
    wire [3:0] G, P;
    wire [4:0] C;
    assign C[0] = C_1;
    genvar i;
    generate
        for (i = 0; i < 4; i = i + 1) begin : Ref_cla_bit
            wire pc;
            and (G[i], A_in[i], B_in[i]);
            xor (P[i], A_in[i], B_in[i]);
            xor (S[i], P[i], C[i]);
            and (pc, P[i], C[i]);
            or  (C[i+1], G[i], pc);
        end
    endgenerate
    assign CO = C[4];
endmodule
