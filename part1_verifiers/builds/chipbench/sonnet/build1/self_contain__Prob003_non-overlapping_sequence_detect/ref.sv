module RefModule (
  input clk, rst_n, data,
  output match, not_match
);
  reg [2:0] pos;
  reg ok, fin, fin_m;
  reg exp_bit, hit;
  always @(*) begin
    case (pos)
      3'd0: exp_bit = 1'b0;
      3'd1: exp_bit = 1'b1;
      3'd2: exp_bit = 1'b1;
      3'd3: exp_bit = 1'b1;
      3'd4: exp_bit = 1'b0;
      default: exp_bit = 1'b0;
    endcase
    hit = ok && (data == exp_bit);
  end
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      pos <= 3'd0; ok <= 1'b1; fin <= 1'b0; fin_m <= 1'b0;
    end else begin
      if (pos == 3'd5) begin
        pos <= 3'd0; ok <= 1'b1; fin <= 1'b1; fin_m <= hit;
      end else begin
        pos <= pos + 3'd1; ok <= hit; fin <= 1'b0; fin_m <= 1'b0;
      end
    end
  end
  assign match     = rst_n & fin & fin_m;
  assign not_match = rst_n & fin & ~fin_m;
endmodule
