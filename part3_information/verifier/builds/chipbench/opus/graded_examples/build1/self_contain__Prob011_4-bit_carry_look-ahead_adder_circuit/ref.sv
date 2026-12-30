module RefModule (
    input  wire [3:0] A_in,
    input  wire [3:0] B_in,
    input  wire       C_1,
    output wire [3:0] S,
    output wire       CO
);
    wire [3:0] G, P, PC;
    wire [4:0] C;     // C[0] = carry in, C[i+1] = carry out of bit i

    buf (C[0], C_1);
    genvar i;
    generate
        for (i = 0; i < 4; i = i + 1) begin : Ref_bit
            and (G[i], A_in[i], B_in[i]);
            xor (P[i], A_in[i], B_in[i]);
            xor (S[i], P[i], C[i]);
            and (PC[i], P[i], C[i]);
            or  (C[i+1], G[i], PC[i]);
        end
    endgenerate
    buf (CO, C[4]);
endmodule
