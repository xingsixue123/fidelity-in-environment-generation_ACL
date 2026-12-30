module RefModule(input clk, rst, data, output reg flag);
  localparam S0=0, S1=1, S2=2, S3=3, S4=4;
  reg [2:0] cs, ns;
  always @(posedge clk or negedge rst) begin
    if (!rst) cs <= S0; else cs <= ns;
  end
  always @(*) begin
    case (cs)
      S0: ns = data ? S1 : S0;
      S1: ns = data ? S2 : S1;
      S2: ns = data ? S3 : S2;
      S3: ns = data ? S4 : S3;
      S4: ns = data ? S1 : S0;
      default: ns = S0;
    endcase
  end
  always @(*) flag = rst && (cs == S4);
endmodule
