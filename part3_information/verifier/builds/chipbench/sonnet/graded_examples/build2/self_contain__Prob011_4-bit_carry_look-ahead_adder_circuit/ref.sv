// Reference: 4-bit carry look-ahead adder. G_i = A_i & B_i, P_i = A_i ^ B_i, S_i = P_i ^ C_(i-1),
// C_i = G_i | (P_i & C_(i-1)), carry-in is C_1 (port name), CO = carry out of bit 3.
module RefModule (
    input  [3:0] A_in,
    input  [3:0] B_in,
    input        C_1,
    output [3:0] S,
    output       CO
);
    wire [3:0] G = A_in & B_in;
    wire [3:0] P = A_in ^ B_in;
    wire c0 = C_1;
    wire c1 = G[0] | (P[0] & c0);
    wire c2 = G[1] | (P[1] & c1);
    wire c3 = G[2] | (P[2] & c2);
    wire c4 = G[3] | (P[3] & c3);
    assign S  = {P[3] ^ c3, P[2] ^ c2, P[1] ^ c1, P[0] ^ c0};
    assign CO = c4;
endmodule
