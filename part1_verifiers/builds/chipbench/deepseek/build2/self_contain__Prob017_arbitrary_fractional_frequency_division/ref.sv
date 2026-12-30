module RefModule (
  input clk_in,
  input rst,
  output reg clk_out
);
  localparam [7:0] M_N   = 8'd87;
  localparam [7:0] C89   = 8'd24;
  localparam [4:0] DIV_E = 5'd8;
  localparam [4:0] DIV_O = 5'd9;
  reg [6:0] cyc_cnt;
  reg [3:0] div_cnt;
  reg       div_sel;
  wire [4:0] div = div_sel ? DIV_O : DIV_E;

  always @(posedge clk_in or negedge rst) begin
    if (!rst) begin
      cyc_cnt <= 7'd0;
      div_cnt <= 4'd0;
      div_sel <= 1'b0;
      clk_out <= 1'b0;
    end else begin
      cyc_cnt <= (cyc_cnt == (M_N - 8'd1)) ? 7'd0 : (cyc_cnt + 7'd1);
      div_cnt <= (div_cnt == (div - 5'd1)) ? 4'd0 : (div_cnt + 4'd1);
      if (cyc_cnt == (C89 - 8'd1)) div_sel <= 1'b1;
      if (cyc_cnt == (M_N - 8'd1)) div_sel <= 1'b0;
      clk_out <= (div_cnt <= ((div >> 2) + 5'd1));
    end
  end
endmodule
