module RefModule (
    input  wire clk_in,
    input  wire rst,
    output wire clk_out
);
    localparam [7:0] M_N   = 8'd87;   // 87 input cycles = 10 output periods
    localparam [7:0] c89   = 8'd24;   // 3 even periods (3*8 = 24 cycles), then 7 odd (7*9)
    localparam [4:0] div_e = 5'd8;
    localparam [4:0] div_o = 5'd9;

    reg [4:0] clk_cnt;    // in-period counter
    reg [7:0] cyc_cnt;    // cycle counter, mod M_N
    reg       div_flag;   // 0: even period (8), 1: odd period (9)
    reg       clk_out_r;

    wire [4:0] div = div_flag ? div_o : div_e;

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            clk_cnt   <= 5'd0;
            cyc_cnt   <= 8'd0;
            div_flag  <= 1'b0;
            clk_out_r <= 1'b0;
        end else begin
            clk_cnt   <= (clk_cnt == div - 5'd1) ? 5'd0 : clk_cnt + 5'd1;
            cyc_cnt   <= (cyc_cnt == M_N - 8'd1) ? 8'd0 : cyc_cnt + 8'd1;
            if (cyc_cnt == c89 - 8'd1 || cyc_cnt == M_N - 8'd1)
                div_flag <= ~div_flag;
            clk_out_r <= (clk_cnt <= (div >> 2) + 5'd1);
        end
    end

    assign clk_out = clk_out_r;
endmodule
