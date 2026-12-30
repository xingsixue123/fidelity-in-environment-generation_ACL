module TopModule(input clk_in, input rst, output reg clk_out);
  parameter M_N = 8'd87;
  parameter c89 = 8'd24;
  parameter div_e = 5'd8;
  parameter div_o = 5'd9;
  reg [7:0] cyc_cnt;
  reg [4:0] cnt;
  reg odd;
  wire [4:0] div = odd ? div_o : div_e;
  always @(posedge clk_in or negedge rst) begin
    if (!rst) begin
      cyc_cnt <= 0; cnt <= 0; odd <= 0; clk_out <= 0;
    end else begin
      cyc_cnt <= (cyc_cnt == M_N - 1) ? 8'd0 : cyc_cnt + 1;
      if (cyc_cnt == c89 - 1) odd <= 1'b1;
      else if (cyc_cnt == M_N - 1) odd <= 1'b0;
      cnt <= (cnt == div - 1) ? 5'd0 : cnt + 1;
      clk_out <= (cnt <= (div >> 2) + 1);
    end
  end
endmodule
