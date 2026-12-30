module RefModule (
  input clk_in, rst,
  output reg clk_out
);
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
      cyc_cnt <= 8'd0; cnt <= 5'd0; odd <= 1'b0; clk_out <= 1'b0;
    end else begin
      clk_out <= (cnt <= ((div >> 2) + 5'd1));
      if (cnt == div - 5'd1) cnt <= 5'd0; else cnt <= cnt + 5'd1;
      if (cyc_cnt == M_N - 8'd1) cyc_cnt <= 8'd0; else cyc_cnt <= cyc_cnt + 8'd1;
      if (cyc_cnt == c89 - 8'd1) odd <= 1'b1;
      else if (cyc_cnt == M_N - 8'd1) odd <= 1'b0;
    end
  end
endmodule
