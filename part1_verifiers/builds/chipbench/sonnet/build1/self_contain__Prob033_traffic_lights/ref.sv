module RefModule (
  input clk, rst_n, pass_request,
  output reg [7:0] clock,
  output reg red, yellow, green
);
  localparam IDLE = 2'd0, S_RED = 2'd1, S_GREEN = 2'd2, S_YEL = 2'd3;
  reg [1:0] state;
  reg [7:0] cnt;
  reg p_red, p_yellow, p_green;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      state <= IDLE; p_red <= 1'b0; p_yellow <= 1'b0; p_green <= 1'b0;
    end else begin
      case (state)
        IDLE: begin p_red <= 1'b0; p_green <= 1'b0; p_yellow <= 1'b0; state <= S_RED; end
        S_RED: begin p_red <= 1'b1; p_green <= 1'b0; p_yellow <= 1'b0; if (cnt == 8'd3) state <= S_GREEN; end
        S_GREEN: begin p_red <= 1'b0; p_green <= 1'b1; p_yellow <= 1'b0; if (cnt == 8'd3) state <= S_YEL; end
        S_YEL: begin p_red <= 1'b0; p_green <= 1'b0; p_yellow <= 1'b1; if (cnt == 8'd3) state <= S_RED; end
      endcase
    end
  end
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) cnt <= 8'd10;
    else if (pass_request && green && cnt > 8'd10) cnt <= 8'd10;
    else if (!green && p_green) cnt <= 8'd60;
    else if (!yellow && p_yellow) cnt <= 8'd5;
    else if (!red && p_red) cnt <= 8'd10;
    else cnt <= cnt - 8'd1;
  end
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin red <= 1'b0; yellow <= 1'b0; green <= 1'b0; end
    else begin red <= p_red; yellow <= p_yellow; green <= p_green; end
  end
  always @(*) clock = cnt;
endmodule
