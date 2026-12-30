module RefModule (
    input  wire clk_in,
    input  wire rst,       // active low
    output wire clk_out
);
    parameter M_N   = 8'd87;
    parameter c89   = 8'd24;  // 8/9 clock switching point
    parameter div_e = 5'd8;   // even period
    parameter div_o = 5'd9;   // odd period

    // 87 input cycles = 3 periods of 8 + 7 periods of 9 (average 8.7).
    reg [3:0] clk_cnt;   // position inside the current output period
    reg [6:0] cyc_cnt;   // position inside the 87-cycle super period
    reg       div_flag;  // 0: 8-cycle periods, 1: 9-cycle periods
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
        else if (cyc_cnt == M_N - 1 || cyc_cnt == c89 - 1) div_flag <= ~div_flag;
    end

    always @(posedge clk_in or negedge rst) begin
        if (!rst)           clk_out_r <= 1'b0;
        else if (!div_flag) clk_out_r <= (clk_cnt <= ((div_e >> 2) + 1));
        else                clk_out_r <= (clk_cnt <= ((div_o >> 2) + 1));
    end

    assign clk_out = clk_out_r;
endmodule
