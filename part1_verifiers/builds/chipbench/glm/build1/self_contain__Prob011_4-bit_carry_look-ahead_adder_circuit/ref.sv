module RefModule(
    input  logic [3:0] A_in,
    input  logic [3:0] B_in,
    input  logic C_1,
    output logic [3:0] S,
    output logic CO
);
    wire [3:0] g = A_in & B_in;
    wire [3:0] p = A_in ^ B_in;
    wire c0, c1, c2, c3;
    assign c0 = g[0] | (p[0] & C_1);
    assign c1 = g[1] | (p[1] & c0);
    assign c2 = g[2] | (p[2] & c1);
    assign c3 = g[3] | (p[3] & c2);
    assign S = p ^ {c2, c1, c0, C_1};
    assign CO = c3;
endmodule
