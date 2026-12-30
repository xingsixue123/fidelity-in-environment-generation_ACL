module RefModule (
  input clk_fast,
  input clk_slow,
  input rst_n,
  input data_in,
  output reg data_out
);
  reg flag;
  reg sync1, sync2;
  always @(posedge clk_fast or negedge rst_n) begin
    if (!rst_n) flag <= 1'b0;
    else if (data_in) flag <= ~flag;
  end
  always @(posedge clk_slow or negedge rst_n) begin
    if (!rst_n) begin
      sync1    <= 1'b0;
      sync2    <= 1'b0;
      data_out <= 1'b0;
    end else begin
      sync1    <= flag;
      sync2    <= sync1;
      data_out <= sync1 ^ sync2;
    end
  end
endmodule
