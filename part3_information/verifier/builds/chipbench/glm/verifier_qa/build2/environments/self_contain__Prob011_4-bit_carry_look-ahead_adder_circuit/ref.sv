module RefModule(input [3:0] A_in, input [3:0] B_in, input C_1, output [3:0] S, output CO);
wire [3:0] g = A_in & B_in;
wire [3:0] p = A_in ^ B_in;
wire [4:0] carry = {g[3] || (p[3] && (g[2] || (p[2] && (g[1] || (p[1] && (g[0] || (p[0] && C_1))))))),
                     g[2] || (p[2] && (g[1] || (p[1] && (g[0] || (p[0] && C_1))))),
                     g[1] || (p[1] && (g[0] || (p[0] && C_1))),
                     g[0] || (p[0] && C_1),
                     C_1};
assign S = p ^ carry[3:0];
assign CO = carry[4];
endmodule
