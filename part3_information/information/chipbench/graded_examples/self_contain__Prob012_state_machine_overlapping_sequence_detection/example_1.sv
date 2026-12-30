module TopModule(input clk, rst, data, output reg flag);
  localparam S0=0, S1=1, S2=2, S3=3, ACC=4;
  reg [2:0] st;
  always @(posedge clk or negedge rst) begin
    if (!rst) begin st <= S0; flag <= 0; end
    else begin
      flag <= (st == ACC);
      case (st)
        S0: st <= data ? S1 : S0;
        S1: st <= data ? S1 : S2;
        S2: st <= data ? S3 : S0;
        S3: st <= data ? ACC : S2;
        ACC: st <= data ? S1 : S2;
        default: st <= S0;
      endcase
    end
  end
endmodule
