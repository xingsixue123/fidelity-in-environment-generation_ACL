`timescale 1ns/1ps

module RefModule(
    input [3:0] A_in,
    input [3:0] B_in,
    input C_1,
    output [3:0] S,
    output CO
);
    wire [3:0] G = A_in & B_in;
    wire [3:0] P = A_in ^ B_in;
    wire C0 = C_1;
    wire C1 = G[0] | (P[0] & C0);
    wire C2 = G[1] | (P[1] & C1);
    wire C3 = G[2] | (P[2] & C2);
    wire C4 = G[3] | (P[3] & C3);

    assign S[0] = P[0] ^ C0;
    assign S[1] = P[1] ^ C1;
    assign S[2] = P[2] ^ C2;
    assign S[3] = P[3] ^ C3;
    assign CO = C4;
endmodule
