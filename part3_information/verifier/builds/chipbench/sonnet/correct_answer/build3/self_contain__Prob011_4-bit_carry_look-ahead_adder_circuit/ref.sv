module RefModule (
    input  wire [3:0] A_in,
    input  wire [3:0] B_in,
    input  wire       C_1,
    output wire [3:0] S,
    output wire       CO
);
    // generate / propagate
    wire [3:0] g = A_in & B_in;
    wire [3:0] p = A_in ^ B_in;
    // carries: c[i+1] = g[i] | (p[i] & c[i]),  c[0] = C_1
    wire c1 = g[0] | (p[0] & C_1);
    wire c2 = g[1] | (p[1] & c1);
    wire c3 = g[2] | (p[2] & c2);
    wire c4 = g[3] | (p[3] & c3);
    assign S  = {p[3] ^ c3, p[2] ^ c2, p[1] ^ c1, p[0] ^ C_1};
    assign CO = c4;
endmodule
