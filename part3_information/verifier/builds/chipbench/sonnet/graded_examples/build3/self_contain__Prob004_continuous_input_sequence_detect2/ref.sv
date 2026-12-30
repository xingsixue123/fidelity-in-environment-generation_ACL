module RefModule(
  input  clk,
  input  rst_n,
  input  data,
  input  data_valid,
  output match
);
  // Moore FSM searching for 0110 in the stream of VALID bits only.
  //   S0: nothing useful seen   S1: "0"   S2: "01"   S3: "011"   ACC: dedicated accept state
  localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, ACC = 3'd4;
  reg [2:0] st;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      st <= S0;
    end else if (st == ACC) begin
      // ACC lasts exactly one cycle. A valid 0 presented now is the first bit of a new
      // search (detections do not overlap); anything else restarts from scratch.
      if (data_valid && !data) st <= S1;
      else                     st <= S0;
    end else if (data_valid) begin
      case (st)
        S0:      st <= data ? S0  : S1;
        S1:      st <= data ? S2  : S1;
        S2:      st <= data ? S3  : S1;
        S3:      st <= data ? S0  : ACC;
        default: st <= S0;
      endcase
    end
    // data_valid low outside ACC: the bit is ignored, state held
  end

  assign match = rst_n & (st == ACC);
endmodule
