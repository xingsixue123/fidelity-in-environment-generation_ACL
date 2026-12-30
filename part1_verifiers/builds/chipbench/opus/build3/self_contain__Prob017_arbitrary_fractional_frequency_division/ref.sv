// Reference model: 8.7x fractional divider (3 periods of 8 + 7 periods of 9 every 87 input cycles).
// clk_out is registered: high while the in-period counter <= (div>>2)+1 = 3 (first rise at the first
// rising edge after reset release). The parity flag flips when cyc_cnt is 23 or 86.
// rst active low; clk_out is 0 while rst is low.
module RefModule (
    input  clk_in,
    input  rst,
    output clk_out
);
    localparam [7:0] M_N = 8'd87;
    localparam [7:0] c89 = 8'd24;
    localparam [4:0] div_e = 5'd8;
    localparam [4:0] div_o = 5'd9;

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
        else if (!div_flag) clk_out_r <= (clk_cnt <= (div_e >> 2) + 1);
        else                clk_out_r <= (clk_cnt <= (div_o >> 2) + 1);
    end
    assign clk_out = clk_out_r;
endmodule
