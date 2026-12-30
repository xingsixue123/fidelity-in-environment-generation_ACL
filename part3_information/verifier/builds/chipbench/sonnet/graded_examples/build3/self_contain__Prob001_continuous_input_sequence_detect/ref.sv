module RefModule(
  input  clk,
  input  rst_n,
  input  a,
  output reg match
);
  // 8-bit shift register holding the 8 most recent bits of a (newest in bit 0)
  reg [7:0] a_tem;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      a_tem <= 8'b0;
      match <= 1'b0;
    end else begin
      a_tem <= {a_tem[6:0], a};
      // registered output: compares the value a_tem held BEFORE this edge
      match <= (a_tem == 8'b0111_0001);
    end
  end
endmodule
