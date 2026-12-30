module RefModule (
  input clk, rst_n,
  input [9:0] money,
  input set, boost,
  output reg [9:0] remain,
  output reg yellow, red
);
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      remain <= 10'd0; yellow <= 1'b0; red <= 1'b0;
    end else begin
      if (set) remain <= remain + money;
      else if (boost) begin if (remain >= 10'd2) remain <= remain - 10'd2; end
      else begin if (remain >= 10'd1) remain <= remain - 10'd1; end
      yellow <= (remain > 10'd0) && (remain < 10'd10);
      red <= boost ? (remain < 10'd2) : (remain < 10'd1);
    end
  end
endmodule
