module RefModule(
  input  clk,
  input  rst_n,
  input  a,
  output match
);
  // 9-bit shift register of the last 9 input bits (newest in bit 0)
  reg [8:0] a_tem;
  reg       match_f;   // registered check of the front half  a_tem[8:6] == 011
  reg       match_b;   // registered check of the back half   a_tem[2:0] == 110

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      a_tem   <= 9'b0;
      match_f <= 1'b0;
      match_b <= 1'b0;
    end else begin
      a_tem   <= {a_tem[7:0], a};
      match_f <= (a_tem[8:6] == 3'b011);
      match_b <= (a_tem[2:0] == 3'b110);
    end
  end

  assign match = match_f & match_b;
endmodule
