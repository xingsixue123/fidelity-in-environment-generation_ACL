module RefModule (
  input clk, rst, d1, d2, sel,
  output reg out1, out2, out3
);
  reg [3:0] amt;   // in units of 0.5 yuan
  always @(posedge clk or negedge rst) begin
    if (!rst) amt <= 4'd0;
    else if (out1 || out2) amt <= 4'd0;
    else if (d1) amt <= amt + 4'd1;
    else if (d2) amt <= amt + 4'd2;
  end
  always @(*) begin
    out1 = 1'b0; out2 = 1'b0; out3 = 1'b0;
    if (rst) begin
      if (!sel) begin
        out1 = (amt >= 4'd3);
        out3 = (amt > 4'd3);
      end else begin
        out2 = (amt >= 4'd5);
        out3 = (amt > 4'd5);
      end
    end
  end
endmodule
