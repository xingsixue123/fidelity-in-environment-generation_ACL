`default_nettype wire

module RefModule (
    input  clk_in,
    input  rst,
    output clk_out
);
    localparam [7:0] M_N   = 8'd87;
    localparam [7:0] C89   = 8'd24;   // 8/9 clock switching point
    localparam [4:0] DIV_E = 5'd8;    // even period
    localparam [4:0] DIV_O = 5'd9;    // odd period

    reg [3:0] clk_cnt;   // in-period counter (starts at 0)
    reg [6:0] cyc_cnt;   // 0 .. M_N-1
    reg       odd;       // period parity: 0 -> 8-cycle periods, 1 -> 9-cycle periods
    reg       out_r;

    wire [4:0] div = odd ? DIV_O : DIV_E;

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            clk_cnt <= 4'd0;
            cyc_cnt <= 7'd0;
            odd     <= 1'b0;
            out_r   <= 1'b0;
        end else begin
            clk_cnt <= (clk_cnt == div - 5'd1) ? 4'd0 : clk_cnt + 4'd1;
            cyc_cnt <= (cyc_cnt == M_N - 8'd1) ? 7'd0 : cyc_cnt + 7'd1;
            if (cyc_cnt == C89 - 8'd1 || cyc_cnt == M_N - 8'd1) odd <= ~odd;
            out_r   <= (clk_cnt <= (div >> 2) + 5'd1);
        end
    end

    // undefined before the first reset; 0 while rst is low (async); registered output afterwards
    reg seen_rst = 1'b0;
    always @(negedge rst) seen_rst = 1'b1;
    assign clk_out = !seen_rst ? 1'bx : (rst === 1'b0) ? 1'b0 : out_r;
endmodule
