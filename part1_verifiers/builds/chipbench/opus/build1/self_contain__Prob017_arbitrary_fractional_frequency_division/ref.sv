// Reference: 8.7x fractional divider. cyc_cnt counts 0..86; the period length is 8 (even) for the
// first 24 input cycles and 9 (odd) for the remaining 63 (flag flips when cyc_cnt is 23 and 86).
// clk_cnt counts inside the current period; clk_out is registered: clk_out <= (clk_cnt <= 3).
// Asynchronous active-low reset; clk_out = 0 while rst is low.
module RefModule (
    input  clk_in,
    input  rst,
    output clk_out
);
    parameter M_N   = 8'd87;
    parameter c89   = 8'd24;
    parameter div_e = 5'd8;
    parameter div_o = 5'd9;
    reg [3:0] clk_cnt;
    reg [6:0] cyc_cnt;
    reg       div_flag;
    reg       clk_out_r;
    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            clk_cnt <= 4'd0; cyc_cnt <= 7'd0; div_flag <= 1'b0; clk_out_r <= 1'b0;
        end else begin
            if (!div_flag) clk_cnt <= (clk_cnt == div_e - 1) ? 4'd0 : clk_cnt + 4'd1;
            else           clk_cnt <= (clk_cnt == div_o - 1) ? 4'd0 : clk_cnt + 4'd1;
            cyc_cnt  <= (cyc_cnt == M_N - 1) ? 7'd0 : cyc_cnt + 7'd1;
            div_flag <= (cyc_cnt == M_N - 1 || cyc_cnt == c89 - 1) ? ~div_flag : div_flag;
            if (!div_flag) clk_out_r <= (clk_cnt <= ((div_e >> 2) + 1));
            else           clk_out_r <= (clk_cnt <= ((div_o >> 2) + 1));
        end
    end
    assign clk_out = clk_out_r;
endmodule
