`timescale 1ns/1ps
`default_nettype wire
module RefModule (
    input  clk_in,
    input  rst,
    output clk_out
);
    // 8.7x fractional divider: 10 output periods per M_N = 87 input cycles = 3 periods of div_e = 8 cycles (cyc_cnt 0..23)
    // followed by 7 periods of div_o = 9 cycles (cyc_cnt 24..86).  The parity flag flips (registered) when the old
    // cyc_cnt is c89-1 and M_N-1.  clk_out (registered) is high while the in-period counter <= (div>>2)+1, i.e. 4 input
    // cycles of every period; the first clk_in posedge after rst is released already raises it.  rst: active low.
    localparam [7:0] M_N   = 8'd87;
    localparam [7:0] c89   = 8'd24;
    localparam [4:0] div_e = 5'd8;
    localparam [4:0] div_o = 5'd9;

    reg [7:0] cyc_cnt;
    reg [4:0] clk_cnt;
    reg       odd;                   // 0: even (8-cycle) periods, 1: odd (9-cycle) periods
    reg       clk_out_r;
    wire [4:0] div = odd ? div_o : div_e;

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            cyc_cnt   <= 8'd0;
            clk_cnt   <= 5'd0;
            odd       <= 1'b0;
            clk_out_r <= 1'b0;
        end else begin
            cyc_cnt   <= (cyc_cnt == M_N - 8'd1) ? 8'd0 : cyc_cnt + 8'd1;
            clk_cnt   <= (clk_cnt == div - 5'd1) ? 5'd0 : clk_cnt + 5'd1;
            if (cyc_cnt == M_N - 8'd1 || cyc_cnt == c89 - 8'd1) odd <= ~odd;
            clk_out_r <= (clk_cnt <= (div >> 2) + 5'd1);
        end
    end
    assign clk_out = clk_out_r;
endmodule
