module RefModule (
  input clk_fast, clk_slow, rst_n, data_in,
  output data_out
);
  reg tog;
  reg s1, s2, s3;
  always @(posedge clk_fast or negedge rst_n) begin
    if (!rst_n) tog <= 1'b0;
    else if (data_in) tog <= ~tog;
  end
  always @(posedge clk_slow or negedge rst_n) begin
    if (!rst_n) begin s1 <= 1'b0; s2 <= 1'b0; s3 <= 1'b0; end
    else begin s1 <= tog; s2 <= s1; s3 <= s2; end
  end
  assign data_out = s2 ^ s3;
endmodule
