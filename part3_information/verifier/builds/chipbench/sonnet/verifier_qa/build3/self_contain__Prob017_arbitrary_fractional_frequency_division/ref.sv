module RefModule (
    input      clk_in,
    input      rst,        // active low, asynchronous
    output reg clk_out
);
    parameter M_N   = 8'd87;   // input cycles per full pattern (10 output periods)
    parameter c89   = 8'd24;   // 8/9 clock switching point
    parameter div_e = 5'd8;    // even period length
    parameter div_o = 5'd9;    // odd period length

    reg [4:0] clk_cnt;         // in-period counter, starts at 0
    reg [7:0] cyc_cnt;         // cycle counter over the M_N-cycle pattern
    reg       odd;             // 0: current period is div_e long, 1: div_o long

    wire [4:0] div = odd ? div_o : div_e;

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            clk_cnt <= 5'd0;
            cyc_cnt <= 8'd0;
            odd     <= 1'b0;
            clk_out <= 1'b0;
        end else begin
            // high while the in-period counter <= (div>>2)+1  (4 input cycles), low for the rest of the period
            clk_out <= (clk_cnt <= ((div >> 2) + 5'd1));
            clk_cnt <= (clk_cnt == div - 5'd1) ? 5'd0 : clk_cnt + 5'd1;
            cyc_cnt <= (cyc_cnt == M_N - 8'd1) ? 8'd0 : cyc_cnt + 8'd1;
            if (cyc_cnt == c89 - 8'd1)      odd <= 1'b1;   // 3 periods of 8 done -> switch to 9
            else if (cyc_cnt == M_N - 8'd1) odd <= 1'b0;   // 7 periods of 9 done -> back to 8
        end
    end
endmodule
