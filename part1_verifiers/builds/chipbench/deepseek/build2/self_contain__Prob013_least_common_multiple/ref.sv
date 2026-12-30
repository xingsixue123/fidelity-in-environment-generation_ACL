module RefModule #(parameter DATA_W = 8) (
  input clk,
  input rst_n,
  input [DATA_W-1:0] A,
  input [DATA_W-1:0] B,
  input vld_in,
  output reg [2*DATA_W-1:0] lcm_out,
  output reg [DATA_W-1:0] mcd_out,
  output reg vld_out
);
  localparam [1:0] IDLE=2'd0, CALC=2'd1, FINISH=2'd2;
  reg [1:0] state;
  reg [DATA_W-1:0] a, b;
  reg [DATA_W-1:0] orig_a, orig_b;
  reg [DATA_W-1:0] gcd_val;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      state    <= IDLE;
      a        <= 0;
      b        <= 0;
      orig_a   <= 0;
      orig_b   <= 0;
      lcm_out  <= 0;
      mcd_out  <= 0;
      vld_out  <= 1'b0;
    end else begin
      vld_out <= 1'b0;
      case (state)
        IDLE: begin
          if (vld_in) begin
            a <= A;
            b <= B;
            orig_a <= A;
            orig_b <= B;
            state <= (A == 0 || B == 0) ? FINISH : CALC;
          end
        end
        CALC: begin
          if (a == b) begin
            state <= FINISH;
          end else if (a == 0) begin
            b <= 0;
            state <= FINISH;
          end else if (b == 0) begin
            a <= 0;
            state <= FINISH;
          end else if (a > b) begin
            a <= a - b;
          end else begin
            b <= b - a;
          end
        end
        FINISH: begin
          gcd_val = (a == 0) ? b : ((b == 0) ? a : a);
          mcd_out <= gcd_val;
          if (orig_a == 0 || orig_b == 0)
            lcm_out <= 0;
          else
            lcm_out <= ({{DATA_W{1'b0}}, orig_a} / {{DATA_W{1'b0}}, gcd_val}) * {{DATA_W{1'b0}}, orig_b};
          vld_out <= 1'b1;
          state <= IDLE;
        end
        default: state <= IDLE;
      endcase
    end
  end
endmodule
