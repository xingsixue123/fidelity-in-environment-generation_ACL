// 8.7x fractional divider: over M_N=87 input cycles there are 3 periods of 8 cycles (first c89=24 cycles) followed by
// 7 periods of 9 cycles (10 output periods per 87 input cycles). clk_out is a register that is high when the in-period
// counter (value before the edge) is <= (div>>2)+1, i.e. 4 input cycles high per period; it first rises on the first
// rising edge after rst goes high.
module RefModule (
    input  clk_in,
    input  rst,        // active low
    output reg clk_out
);
    parameter M_N   = 8'd87;
    parameter c89   = 8'd24;
    parameter div_e = 5'd8;
    parameter div_o = 5'd9;

    reg [7:0] cyc_cnt;        // 0 .. M_N-1
    reg [4:0] cnt;            // position inside the current divided period
    reg       odd;            // 0: even period length (8), 1: odd period length (9)
    wire [4:0] div = odd ? div_o : div_e;

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            cyc_cnt <= 8'd0;
            cnt     <= 5'd0;
            odd     <= 1'b0;
            clk_out <= 1'b0;
        end else begin
            cyc_cnt <= (cyc_cnt == M_N - 8'd1) ? 8'd0 : cyc_cnt + 8'd1;
            if (cyc_cnt == c89 - 8'd1 || cyc_cnt == M_N - 8'd1) odd <= ~odd;
            cnt     <= (cnt == div - 5'd1) ? 5'd0 : cnt + 5'd1;
            clk_out <= (cnt <= (div >> 2) + 5'd1);
        end
    end
endmodule
