module RefModule(input clk, input rst_n, input valid_a, input data_a,
                 output reg ready_a, output reg valid_b, output reg [5:0] data_b);
  reg [5:0] data_r;
  reg [2:0] cnt;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      cnt <= 3'd0;
      data_r <= 6'd0;
      data_b <= 6'd0;
      valid_b <= 1'b0;
      ready_a <= 1'b0;
    end else begin
      cnt <= (~ready_a || ~valid_a) ? cnt : (cnt == 3'd5 ? 3'd0 : cnt + 1'b1);
      data_r <= (ready_a && valid_a) ? {data_a, data_r[5:1]} : data_r;
      data_b <= (cnt == 3'd5 && valid_a) ? {data_a, data_r[5:1]} : data_b;
      valid_b <= (cnt == 3'd5 && valid_a);
      ready_a <= 1'b1;
    end
  end
endmodule
