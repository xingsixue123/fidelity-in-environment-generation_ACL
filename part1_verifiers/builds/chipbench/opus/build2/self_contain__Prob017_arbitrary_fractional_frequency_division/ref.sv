`timescale 1 ps/1 ps
// Reference: 8.7x fractional divider: per 87 input cycles, 3 periods of 8 then 7 periods of 9
// (parity flips at cyc_cnt == c89-1 = 23 and M_N-1 = 86). clk_out is a register:
// clk_out <= (in-period counter <= (div>>2)+1 = 3), i.e. high for the first 4 input cycles of
// every period, first rising at the first clk_in edge after reset release.
// rst: asynchronous active low, clk_out 0 while low.
module RefModule (
    input  wire clk_in,
    input  wire rst,
    output wire clk_out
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
        if (!rst)           clk_cnt <= 4'd0;
        else if (!div_flag) clk_cnt <= (clk_cnt == div_e - 1) ? 4'd0 : clk_cnt + 4'd1;
        else                clk_cnt <= (clk_cnt == div_o - 1) ? 4'd0 : clk_cnt + 4'd1;
    end
    always @(posedge clk_in or negedge rst) begin
        if (!rst) cyc_cnt <= 7'd0;
        else      cyc_cnt <= (cyc_cnt == M_N - 1) ? 7'd0 : cyc_cnt + 7'd1;
    end
    always @(posedge clk_in or negedge rst) begin
        if (!rst) div_flag <= 1'b0;
        else      div_flag <= (cyc_cnt == M_N - 1 || cyc_cnt == c89 - 1) ? ~div_flag : div_flag;
    end
    always @(posedge clk_in or negedge rst) begin
        if (!rst)           clk_out_r <= 1'b0;
        else if (!div_flag) clk_out_r <= (clk_cnt <= ((div_e >> 2) + 1));
        else                clk_out_r <= (clk_cnt <= ((div_o >> 2) + 1));
    end
    assign clk_out = clk_out_r;
endmodule
