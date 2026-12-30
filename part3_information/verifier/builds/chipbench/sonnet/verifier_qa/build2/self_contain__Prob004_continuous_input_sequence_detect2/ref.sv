module RefModule (
    input  clk,
    input  rst_n,
    input  data,
    input  data_valid,
    output match
);
  // S0: nothing useful seen, S1: "0", S2: "01", S3: "011", S4: accept state ("0110" completed)
  localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
  reg [2:0] state;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) state <= S0;
    else if (!data_valid) begin
      // invalid data is ignored; only the accept state restarts the detection
      if (state == S4) state <= S0;
    end else begin
      case (state)
        S0:      state <= data ? S0 : S1;
        S1:      state <= data ? S2 : S1;
        S2:      state <= data ? S3 : S1;
        S3:      state <= data ? S0 : S4;
        S4:      state <= data ? S0 : S1;   // a valid 0 in the match cycle starts a new 0110
        default: state <= S0;
      endcase
    end
  end

  assign match = rst_n & (state == S4);     // Moore output
endmodule
