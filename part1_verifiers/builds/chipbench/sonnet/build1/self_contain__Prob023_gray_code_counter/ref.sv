module RefModule (
  input clk, rst_n,
  output reg [3:0] gray_out
);
  reg phase;
  function [3:0] g2b(input [3:0] g);
    g2b = {g[3], g[3]^g[2], g[3]^g[2]^g[1], g[3]^g[2]^g[1]^g[0]};
  endfunction
  function [3:0] b2g(input [3:0] b);
    b2g = b ^ (b >> 1);
  endfunction
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      gray_out <= 4'b0000; phase <= 1'b0;
    end else begin
      phase <= ~phase;
      if (phase) gray_out <= b2g(g2b(gray_out) + 4'd1);
    end
  end
endmodule
