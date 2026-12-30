module RefModule(
  input            clk,
  input            rst_n,
  input            valid_a,
  input            data_a,
  output reg       ready_a,
  output reg       valid_b,
  output reg [5:0] data_b
);
  reg [2:0] cnt;    // number of bits of the current word received so far (0..5)
  reg [4:0] part;   // bits received so far (first received bit in bit 0)

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      ready_a <= 1'b0;
      valid_b <= 1'b0;
      data_b  <= 6'b0;
      cnt     <= 3'd0;
      part    <= 5'b0;
    end else begin
      ready_a <= 1'b1;                 // rises at the first edge after reset release, then stays high
      valid_b <= 1'b0;                 // one-cycle pulse
      if (ready_a && valid_a) begin    // handshake on the input side
        if (cnt == 3'd5) begin
          data_b  <= {data_a, part};   // sixth (last) bit lands in the MSB
          valid_b <= 1'b1;
          cnt     <= 3'd0;
        end else begin
          part[cnt[2:0]] <= data_a;    // first bit -> LSB
          cnt     <= cnt + 3'd1;
        end
      end
    end
  end
endmodule
