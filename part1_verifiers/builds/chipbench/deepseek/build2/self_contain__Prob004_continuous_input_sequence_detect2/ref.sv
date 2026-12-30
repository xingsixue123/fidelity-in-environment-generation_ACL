module RefModule (
  input clk,
  input rst_n,
  input data,
  input data_valid,
  output match
);
  localparam [2:0] S0=3'd0, S1=3'd1, S2=3'd2, S3=3'd3, ACCEPT=3'd4;
  reg [2:0] state, next;

  always @(*) begin
    next = state;
    if (!data_valid) next = S0;
    else begin
      case (state)
        S0: next = data ? S0 : S1;
        S1: next = data ? S2 : S1;
        S2: next = data ? S3 : S1;
        S3: next = data ? S0 : ACCEPT;
        ACCEPT: next = data ? S0 : S1;
        default: next = S0;
      endcase
    end
  end

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) state <= S0;
    else state <= next;
  end
  assign match = (rst_n != 0) && (state == ACCEPT);
endmodule
