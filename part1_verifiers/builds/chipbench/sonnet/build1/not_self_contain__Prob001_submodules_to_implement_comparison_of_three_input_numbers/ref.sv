module RefModule (
  input clk, rst_n,
  input [7:0] a, b, c,
  output reg [7:0] d
);
  reg [7:0] ar, br, cr;
  function [7:0] min2(input [7:0] x, input [7:0] y);
    min2 = (x < y) ? x : y;
  endfunction
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      ar <= 8'd0; br <= 8'd0; cr <= 8'd0; d <= 8'd0;
    end else begin
      ar <= a; br <= b; cr <= c;
      d <= min2(min2(ar, br), cr);
    end
  end
endmodule
