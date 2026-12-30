module RefModule (
  input clk,
  input rst_n,
  input [7:0] data_in,
  input valid_a,
  input ready_b,
  output ready_a,
  output reg valid_b,
  output reg [9:0] data_out
);
  reg [2:0] cnt;
  reg [9:0] acc;
  assign ready_a = !(valid_b && !ready_b);

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      cnt     <= 3'd0;
      acc     <= 10'd0;
      valid_b <= 1'b0;
      data_out <= 10'd0;
    end else begin
      if (valid_b && ready_b) valid_b <= 1'b0;
      if (valid_a && ready_a) begin
        if (cnt == 3'd0) begin
          acc <= {2'b0, data_in};
          data_out <= {2'b0, data_in};
          cnt <= 3'd1;
        end else if (cnt == 3'd3) begin
          data_out <= acc + {2'b0, data_in};
          valid_b <= 1'b1;
          cnt <= 3'd0;
        end else begin
          acc <= acc + {2'b0, data_in};
          data_out <= acc + {2'b0, data_in};
          cnt <= cnt + 3'd1;
        end
      end
    end
  end
endmodule
