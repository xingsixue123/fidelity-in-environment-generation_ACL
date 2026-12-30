module RefModule (
  input clk,
  input rst_n,
  output reg [3:0] gray_out
);
  reg tick;
  reg [3:0] bin;
  reg [3:0] next_bin;
  integer i;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      gray_out <= 4'd0;
      tick     <= 1'b0;
    end else begin
      tick <= ~tick;
      if (tick) begin
        bin[3] = gray_out[3];
        for (i = 2; i >= 0; i = i - 1)
          bin[i] = bin[i+1] ^ gray_out[i];
        next_bin = bin + 4'd1;
        gray_out <= next_bin ^ (next_bin >> 1);
      end
    end
  end
endmodule
