module RefModule (
    input  [3:0] A_in,
    input  [3:0] B_in,
    input  C_1,
    output [3:0] S,
    output CO
);
    wire [3:0] G, P;
    wire [4:0] C;
    assign G = A_in & B_in;
    assign P = A_in ^ B_in;
    assign C[0] = C_1;
    assign S[0] = P[0] ^ C[0];
    assign C[1] = G[0] | (P[0] & C[0]);
    assign S[1] = P[1] ^ C[1];
    assign C[2] = G[1] | (P[1] & C[1]);
    assign S[2] = P[2] ^ C[2];
    assign C[3] = G[2] | (P[2] & C[2]);
    assign S[3] = P[3] ^ C[3];
    assign C[4] = G[3] | (P[3] & C[3]);
    assign CO = C[4];
endmodule
