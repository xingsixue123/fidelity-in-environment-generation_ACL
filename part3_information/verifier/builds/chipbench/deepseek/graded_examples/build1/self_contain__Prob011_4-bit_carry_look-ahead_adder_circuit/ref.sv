module RefModule(
    input [3:0] A_in,
    input [3:0] B_in,
    input C_1,
    output [3:0] S,
    output CO
);
    wire [3:0] g = A_in & B_in;
    wire [3:0] p = A_in ^ B_in;
    wire [4:0] c;
    assign c[0] = C_1;
    genvar i;
    generate
        for (i=0; i<4; i=i+1) begin : g_adder
            assign S[i] = p[i] ^ c[i];
            assign c[i+1] = g[i] | (p[i] & c[i]);
        end
    endgenerate
    assign CO = c[4];
endmodule
