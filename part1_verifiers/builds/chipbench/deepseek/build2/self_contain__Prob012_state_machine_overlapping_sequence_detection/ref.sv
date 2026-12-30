module RefModule (
  input clk,
  input rst,
  input data,
  output reg flag
);
  localparam [2:0] S0=3'd0, S1=3'd1, S2=3'd2, S3=3'd3, ACCEPT=3'd4;
  reg [2:0] state, next;
  always @(*) begin
    case (state)
      S0: next = data ? S1 : S0;
      S1: next = data ? S1 : S2;
      S2: next = data ? S3 : S1;
      S3: next = data ? ACCEPT : S1;
      ACCEPT: next = data ? S1 : S2;
      default: next = S0;
    endcase
  end
  always @(posedge clk or negedge rst) begin
    if (!rst) begin
      state <= S0;
      flag  <= 1'b0;
    end else begin
      state <= next;
      flag  <= (state == ACCEPT);
    end
  end
endmodule
