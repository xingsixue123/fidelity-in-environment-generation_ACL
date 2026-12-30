module RefModule (
  input clk, rst_n, data, data_valid,
  output match
);
  localparam S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
  reg [2:0] st;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) st <= S0;
    else begin
      case (st)
        S0: if (data_valid) st <= data ? S0 : S1;
        S1: if (data_valid) st <= data ? S2 : S1;
        S2: if (data_valid) st <= data ? S3 : S1;
        S3: if (data_valid) st <= data ? S0 : S4;
        S4: if (data_valid) st <= data ? S0 : S1; else st <= S0;
        default: st <= S0;
      endcase
    end
  end
  assign match = (st == S4);
endmodule
