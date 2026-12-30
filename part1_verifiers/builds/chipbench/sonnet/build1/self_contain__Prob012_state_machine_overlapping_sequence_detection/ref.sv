module RefModule (
  input clk, rst, data,
  output reg flag
);
  localparam S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
  reg [2:0] st;
  always @(posedge clk or negedge rst) begin
    if (!rst) begin
      st <= S0; flag <= 1'b0;
    end else begin
      flag <= (st == S4);
      case (st)
        S0: st <= data ? S1 : S0;
        S1: st <= data ? S1 : S2;
        S2: st <= data ? S3 : S0;
        S3: st <= data ? S4 : S2;
        S4: st <= data ? S1 : S2;
        default: st <= S0;
      endcase
    end
  end
endmodule
