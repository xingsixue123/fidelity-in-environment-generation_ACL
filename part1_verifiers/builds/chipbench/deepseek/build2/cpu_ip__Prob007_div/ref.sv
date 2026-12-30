module RefModule (
  input clk,
  input rst,
  input signed_div_i,
  input [31:0] opdata1_i,
  input [31:0] opdata2_i,
  input start_i,
  input annul_i,
  output reg [63:0] result_o,
  output reg ready_o
);
  localparam [1:0] IDLE = 2'd0, BUSY = 2'd1, DONE = 2'd2;
  reg [1:0] state;
  reg [5:0] count;
  reg [32:0] a_abs, b_abs;
  reg sign_q, sign_r;
  reg [5:0] target;

  reg [32:0] q_abs, r_abs;
  reg [31:0] q32, r32;

  always @(posedge clk) begin
    if (rst) begin
      state    <= IDLE;
      count    <= 6'd0;
      target   <= 6'd34;
      a_abs    <= 33'd0;
      b_abs    <= 33'd0;
      sign_q   <= 1'b0;
      sign_r   <= 1'b0;
      result_o <= 64'd0;
      ready_o  <= 1'b0;
    end else begin
      case (state)
        IDLE: begin
          ready_o <= 1'b0;
          result_o <= 64'd0;
          if (start_i) begin
            count <= 6'd0;
            if (opdata2_i == 32'd0) begin
              target <= 6'd2;
              a_abs  <= 33'd0;
              b_abs  <= 33'd1;
              sign_q <= 1'b0;
              sign_r <= 1'b0;
            end else begin
              target <= 6'd34;
              if (signed_div_i) begin
                a_abs <= opdata1_i[31] ? ({1'b0, ~opdata1_i} + 33'd1) : {1'b0, opdata1_i};
                b_abs <= opdata2_i[31] ? ({1'b0, ~opdata2_i} + 33'd1) : {1'b0, opdata2_i};
                sign_q <= opdata1_i[31] ^ opdata2_i[31];
                sign_r <= opdata1_i[31];
              end else begin
                a_abs <= {1'b0, opdata1_i};
                b_abs <= {1'b0, opdata2_i};
                sign_q <= 1'b0;
                sign_r <= 1'b0;
              end
            end
            state <= BUSY;
          end
        end
        BUSY: begin
          if (annul_i) begin
            state <= IDLE;
            ready_o <= 1'b0;
            result_o <= 64'd0;
          end else if (count == target - 6'd1) begin
            if (!start_i) begin
              state <= IDLE;
              ready_o <= 1'b0;
              result_o <= 64'd0;
            end else begin
              if ((b_abs == 33'd0) || (target == 6'd2)) begin
                result_o <= 64'd0;
              end else begin
                q_abs = a_abs / b_abs;
                r_abs = a_abs % b_abs;
                q32 = q_abs[31:0];
                r32 = r_abs[31:0];
                if (sign_q) q32 = ~q32 + 32'd1;
                if (sign_r) r32 = ~r32 + 32'd1;
                result_o <= {r32, q32};
              end
              ready_o <= 1'b1;
              state <= DONE;
            end
          end else begin
            count <= count + 6'd1;
          end
        end
        DONE: begin
          if (!start_i) begin
            ready_o <= 1'b0;
            result_o <= 64'd0;
            state <= IDLE;
          end else if (annul_i) begin
            ready_o <= 1'b0;
            result_o <= 64'd0;
            state <= IDLE;
          end
        end
        default: state <= IDLE;
      endcase
    end
  end
endmodule
