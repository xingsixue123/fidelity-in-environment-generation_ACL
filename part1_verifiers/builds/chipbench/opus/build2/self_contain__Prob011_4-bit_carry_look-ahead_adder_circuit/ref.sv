`timescale 1 ps/1 ps
// Reference: 4-bit carry look-ahead adder, {CO, S} = A_in + B_in + C_1.
module RefModule (
    input  wire [3:0] A_in,
    input  wire [3:0] B_in,
    input  wire       C_1,
    output wire [3:0] S,
    output wire       CO
);
    wire [3:0] G = A_in & B_in;
    wire [3:0] P = A_in ^ B_in;
    wire [4:0] C;
    assign C[0] = C_1;
    genvar i;
    generate
        for (i = 0; i < 4; i = i + 1) begin : g_bit
            assign C[i+1] = G[i] | (P[i] & C[i]);
            assign S[i]   = P[i] ^ C[i];
        end
    endgenerate
    assign CO = C[4];
endmodule
