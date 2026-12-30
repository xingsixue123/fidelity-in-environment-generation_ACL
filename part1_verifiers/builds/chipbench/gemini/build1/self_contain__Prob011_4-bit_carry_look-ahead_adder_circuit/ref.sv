module RefModule (
    input  wire [3:0] A_in,
    input  wire [3:0] B_in,
    input  wire       C_1,
    output wire [3:0] S,
    output wire       CO
);
    wire [3:0] G, P;
    wire       C0, C1, C2;

    assign G = A_in & B_in;
    assign P = A_in ^ B_in;

    assign C0 = G[0] | (P[0] & C_1);
    assign C1 = G[1] | (P[1] & C0);
    assign C2 = G[2] | (P[2] & C1);
    assign CO = G[3] | (P[3] & C2);

    assign S[0] = P[0] ^ C_1;
    assign S[1] = P[1] ^ C0;
    assign S[2] = P[2] ^ C1;
    assign S[3] = P[3] ^ C2;
endmodule
