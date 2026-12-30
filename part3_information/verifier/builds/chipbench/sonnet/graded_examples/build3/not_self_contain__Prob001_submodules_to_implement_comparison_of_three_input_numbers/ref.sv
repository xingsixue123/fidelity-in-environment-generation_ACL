// Reference for "minimum of three 8-bit unsigned numbers, two cycles of latency".
//   stage 1 (edge k)  : s1 <= min(a,b,c)            (async active-low reset -> 0)
//   stage 2 (edge k+1): d  <= s1                    (async active-low reset -> 0)
// => at each rising edge d takes the minimum of a,b,c sampled at the previous rising edge;
//    d is 0 while rst_n is low and stays 0 through the first rising edge after release.
module RefModule(
  input        clk,
  input        rst_n,
  input  [7:0] a,
  input  [7:0] b,
  input  [7:0] c,
  output reg [7:0] d
);
  reg  [7:0] s1;
  wire [7:0] m_ab  = (a < b)       ? a    : b;
  wire [7:0] m_abc = (m_ab < c)    ? m_ab : c;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      s1 <= 8'd0;
      d  <= 8'd0;
    end else begin
      s1 <= m_abc;
      d  <= s1;
    end
  end
endmodule
