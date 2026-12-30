module TopModule #(parameter DATA_W = 8)(input clk, input rst_n, input [DATA_W-1:0] A, input [DATA_W-1:0] B,
  input vld_in, output reg [2*DATA_W-1:0] lcm_out, output reg [DATA_W-1:0] mcd_out, output reg vld_out);
  localparam IDLE=2'd0, CALC=2'd1, FIN=2'd2;
  reg [1:0] state;
  reg [DATA_W-1:0] a, b;
  reg [2*DATA_W-1:0] prod;
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin state <= IDLE; a <= 0; b <= 0; prod <= 0; lcm_out <= 0; mcd_out <= 0; vld_out <= 0; end
    else begin
      case (state)
        IDLE: begin
          vld_out <= 1'b0;
          if (vld_in) begin a <= A; b <= B; prod <= A * B; state <= CALC; end
        end
        CALC: begin
          if (a > b) a <= a - b;
          else if (b > a) b <= b - a;
          else begin
            mcd_out <= a;
            lcm_out <= (a == 0) ? 0 : prod / a;
            vld_out <= 1'b1;
            state <= FIN;
          end
        end
        FIN: begin vld_out <= 1'b0; state <= IDLE; end
        default: state <= IDLE;
      endcase
    end
endmodule
