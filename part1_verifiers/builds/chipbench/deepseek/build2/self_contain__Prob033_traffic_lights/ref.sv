module RefModule (
  input clk,
  input rst_n,
  input pass_request,
  output reg [7:0] clock,
  output reg red,
  output reg yellow,
  output reg green
);
  localparam [1:0] IDLE=2'd0, RED=2'd1, GREEN=2'd2, YELLOW=2'd3;
  reg [1:0] cur, pend;
  reg [7:0] cnt;
  reg [1:0] start_cnt;
  reg reload_pending;

  function [7:0] limit;
    input [1:0] state;
    begin
      case (state)
        RED:    limit = 8'd10;
        GREEN:  limit = 8'd60;
        YELLOW: limit = 8'd5;
        default: limit = 8'd10;
      endcase
    end
  endfunction

  function [1:0] nxt;
    input [1:0] state;
    begin
      case (state)
        RED:    nxt = GREEN;
        GREEN:  nxt = YELLOW;
        YELLOW: nxt = RED;
        default: nxt = RED;
      endcase
    end
  endfunction

  always @(*) begin
    clock = cnt;
  end

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      cur       <= IDLE;
      pend      <= IDLE;
      cnt       <= 8'd10;
      start_cnt <= 2'd0;
      reload_pending <= 1'b0;
      red       <= 1'b0;
      yellow    <= 1'b0;
      green     <= 1'b0;
    end else begin
      if (start_cnt < 2'd3) begin
        red <= 1'b0; yellow <= 1'b0; green <= 1'b0;
        if (start_cnt == 2'd0) begin
          start_cnt <= 2'd1;
          cnt <= 8'd9;
        end else if (start_cnt == 2'd1) begin
          start_cnt <= 2'd2;
          cnt <= 8'd8;
          pend <= RED;
        end else begin
          start_cnt <= 2'd3;
          cnt <= 8'd10;
          cur <= RED;
          pend <= RED;
          reload_pending <= 1'b0;
          red <= 1'b1;
        end
      end else begin
        red    <= (cur == RED);
        yellow <= (cur == YELLOW);
        green  <= (cur == GREEN);

        if (cnt == 8'd3)
          pend <= nxt(cur);

        if (cur != pend) begin
          cur <= pend;
          reload_pending <= 1'b1;
          cnt <= cnt - 8'd1;
        end else if (reload_pending) begin
          cnt <= limit(cur);
          reload_pending <= 1'b0;
        end else begin
          cnt <= cnt - 8'd1;
        end

        if (pass_request && (cur == GREEN) && (cnt > 8'd10) && (cur == pend))
          cnt <= 8'd10;
      end
    end
  end
endmodule
