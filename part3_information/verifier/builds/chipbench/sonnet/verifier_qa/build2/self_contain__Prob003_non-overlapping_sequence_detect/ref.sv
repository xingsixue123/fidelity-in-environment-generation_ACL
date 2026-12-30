module RefModule (
    input  clk,
    input  rst_n,
    input  data,
    output reg match,
    output reg not_match
);
  // Sk : k bits of the current 6-bit group consumed, all equal to the prefix of 011100
  // Ek : k bits consumed, group already known to differ
  // MT / NM : 6th bit consumed, group matched / did not match (one-cycle output state)
  localparam [3:0] S0 = 4'd0, S1 = 4'd1, S2 = 4'd2, S3 = 4'd3, S4 = 4'd4, S5 = 4'd5,
                   E1 = 4'd6, E2 = 4'd7, E3 = 4'd8, E4 = 4'd9, E5 = 4'd10,
                   MT = 4'd11, NM = 4'd12;
  reg [3:0] state;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) state <= S0;
    else begin
      case (state)
        S0, MT, NM: state <= data ? E1 : S1;   // first bit of a group (0 expected)
        S1:         state <= data ? S2 : E2;   // 1 expected
        S2:         state <= data ? S3 : E3;   // 1 expected
        S3:         state <= data ? S4 : E4;   // 1 expected
        S4:         state <= data ? E5 : S5;   // 0 expected
        S5:         state <= data ? NM : MT;   // 0 expected
        E1:         state <= E2;
        E2:         state <= E3;
        E3:         state <= E4;
        E4:         state <= E5;
        E5:         state <= NM;
        default:    state <= S0;
      endcase
    end
  end

  // Moore outputs: function of the state only (0 while reset is low)
  always @(*) begin
    match     = 1'b0;
    not_match = 1'b0;
    if (rst_n) begin
      if (state == MT) match     = 1'b1;
      if (state == NM) not_match = 1'b1;
    end
  end
endmodule
