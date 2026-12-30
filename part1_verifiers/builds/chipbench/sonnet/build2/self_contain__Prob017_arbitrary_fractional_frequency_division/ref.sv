// 8.7x fractional divider. 87 input cycles = 3 periods of 8 followed by 7 periods of 9.
// cyc_cnt counts 0..M_N-1; the period parity flag flips at cyc_cnt==c89-1 and cyc_cnt==M_N-1.
// clk_cnt counts 0..div-1 within a period; clk_out is registered: clk_out <= (clk_cnt <= (div>>2)+1)
// (=> high for 4 input cycles of every period, first rise at the first clk_in edge after rst goes high).
// rst: active low, asynchronous (clk_out is 0 while rst is low).
module RefModule #(
    parameter [7:0] M_N   = 8'd87,
    parameter [7:0] c89   = 8'd24,
    parameter [4:0] div_e = 5'd8,
    parameter [4:0] div_o = 5'd9
) (
    input  clk_in,
    input  rst,
    output reg clk_out
);
    reg [7:0] cyc_cnt;
    reg [4:0] clk_cnt;
    reg       odd;                       // 0: even period (div_e), 1: odd period (div_o)
    wire [4:0] div = odd ? div_o : div_e;

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            cyc_cnt <= 8'd0;
            clk_cnt <= 5'd0;
            odd     <= 1'b0;
            clk_out <= 1'b0;
        end else begin
            clk_out <= (clk_cnt <= ((div >> 2) + 5'd1));
            cyc_cnt <= (cyc_cnt == M_N - 8'd1) ? 8'd0 : cyc_cnt + 8'd1;
            if (cyc_cnt == c89 - 8'd1 || cyc_cnt == M_N - 8'd1) odd <= ~odd;
            clk_cnt <= (clk_cnt == div - 5'd1) ? 5'd0 : clk_cnt + 5'd1;
        end
    end
endmodule
