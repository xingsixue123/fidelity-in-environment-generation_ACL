module RefModule (
  input clk, rst_n,
  input [3:0] mul_a, mul_b,
  output reg [7:0] mul_out
);
  reg [7:0] s0, s1;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      s0 <= 8'd0; s1 <= 8'd0; mul_out <= 8'd0;
    end else begin
      s0 <= (mul_b[0] ? {4'b0, mul_a} : 8'd0) + (mul_b[1] ? {3'b0, mul_a, 1'b0} : 8'd0);
      s1 <= (mul_b[2] ? {2'b0, mul_a, 2'b0} : 8'd0) + (mul_b[3] ? {1'b0, mul_a, 3'b0} : 8'd0);
      mul_out <= s0 + s1;
    end
  end
endmodule
