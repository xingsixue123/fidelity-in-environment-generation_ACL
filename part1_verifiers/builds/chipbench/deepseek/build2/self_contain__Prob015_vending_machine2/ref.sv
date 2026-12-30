module RefModule (
  input clk,
  input rst,
  input d1,
  input d2,
  input sel,
  output reg out1,
  output reg out2,
  output reg out3
);
  reg [5:0] amount;
  wire [5:0] price = sel ? 6'd5 : 6'd3;
  always @(posedge clk or negedge rst) begin
    if (!rst) begin
      amount <= 6'd0;
      out1   <= 1'b0;
      out2   <= 1'b0;
      out3   <= 1'b0;
    end else begin
      out1 <= 1'b0;
      out2 <= 1'b0;
      out3 <= 1'b0;
      if (amount >= price) begin
        if (sel) out2 <= 1'b1;
        else     out1 <= 1'b1;
        if (amount > price) out3 <= 1'b1;
        amount <= 6'd0;
      end else begin
        amount <= amount + (d1 ? 6'd1 : (d2 ? 6'd2 : 6'd0));
      end
    end
  end
endmodule
