module RefModule(input [3:0] A_in, B_in, input C_1,
                 output [3:0] S, output CO);
  wire [4:0] c;
  wire [3:0] p, g;
  genvar k;
  assign c[0] = C_1;
  generate
    for (k = 0; k < 4; k = k + 1) begin : cla
      assign p[k] = A_in[k] ^ B_in[k];
      assign g[k] = A_in[k] & B_in[k];
      assign S[k] = p[k] ^ c[k];
      assign c[k+1] = g[k] | (p[k] & c[k]);
    end
  endgenerate
  assign CO = c[4];
endmodule
