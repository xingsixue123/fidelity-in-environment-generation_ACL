module RefModule(
  input            clk,
  input            rst_n,
  input      [7:0] data_in,
  input            valid_a,
  input            ready_b,
  output           ready_a,
  output reg       valid_b,
  output reg [9:0] data_out
);
  reg [1:0] cnt;                       // inputs of the current group received so far (mod 4)

  assign ready_a = ~valid_b | ready_b; // low only while valid_b is high and ready_b is low
  wire take = valid_a & ready_a;       // input handshake

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      cnt      <= 2'd0;
      valid_b  <= 1'b0;
      data_out <= 10'd0;
    end else begin
      if (take) begin
        // running sum; the first input of a group restarts it
        data_out <= (cnt == 2'd0) ? {2'b00, data_in} : (data_out + {2'b00, data_in});
        cnt      <= cnt + 2'd1;        // wraps 3 -> 0
      end
      // valid_b is set by the 4th input and held until the consumer takes it
      if (take && cnt == 2'd3)       valid_b <= 1'b1;
      else if (valid_b && ready_b)   valid_b <= 1'b0;
    end
  end
endmodule
