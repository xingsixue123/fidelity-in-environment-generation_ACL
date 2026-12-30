module RefModule (
  input clk, rst_n, valid_a, data_a,
  output reg ready_a, valid_b,
  output reg [5:0] data_b
);
  reg [2:0] cnt;
  reg [4:0] sh;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      ready_a <= 1'b0; valid_b <= 1'b0; data_b <= 6'b0; cnt <= 3'd0; sh <= 5'b0;
    end else begin
      ready_a <= 1'b1;
      valid_b <= 1'b0;
      if (valid_a && ready_a) begin
        if (cnt == 3'd5) begin
          data_b <= {data_a, sh};
          valid_b <= 1'b1;
          cnt <= 3'd0;
        end else begin
          sh[cnt] <= data_a;
          cnt <= cnt + 3'd1;
        end
      end
    end
  end
endmodule
