module RefModule (
  input clk_in,
  input rst,
  output clk_out7
);
  reg [2:0] cntp, cntn;
  reg clkp, clkn;
  always @(posedge clk_in or negedge rst) begin
    if (!rst) begin
      cntp <= 3'd0;
      clkp <= 1'b0;
    end else begin
      cntp <= (cntp == 3'd6) ? 3'd0 : (cntp + 3'd1);
      if (cntp == 3'd3) clkp <= 1'b1;
      else if (cntp == 3'd6) clkp <= 1'b0;
    end
  end
  always @(negedge clk_in or negedge rst) begin
    if (!rst) begin
      cntn <= 3'd0;
      clkn <= 1'b0;
    end else begin
      cntn <= (cntn == 3'd6) ? 3'd0 : (cntn + 3'd1);
      if (cntn == 3'd3) clkn <= 1'b1;
      else if (cntn == 3'd6) clkn <= 1'b0;
    end
  end
  assign clk_out7 = clkp | clkn;
endmodule
