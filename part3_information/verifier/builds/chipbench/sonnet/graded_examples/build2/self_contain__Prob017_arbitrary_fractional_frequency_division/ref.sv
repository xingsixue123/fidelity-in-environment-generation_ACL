// Reference 8.7x fractional divider (per the Clarification).
//  cyc_cnt counts 0..M_N-1 (86), div_flag (0 = even period of 8, 1 = odd period of 9) toggles at cyc_cnt = c89-1 (23) and M_N-1 (86)
//  (visible from the next cycle on), clk_cnt is the in-period counter (0..div-1), clk_out is registered:
//  clk_out <= (clk_cnt <= (div>>2)+1)  -> 4 high cycles per period, first rise at the first clk_in edge after reset release.
//  rst (active low) clears everything asynchronously: clk_out is 0 while rst is low.
module RefModule (
    input  wire clk_in,
    input  wire rst,
    output wire clk_out
);
    localparam [7:0] M_N   = 8'd87;
    localparam [7:0] c89   = 8'd24;
    localparam [4:0] div_e = 5'd8;
    localparam [4:0] div_o = 5'd9;

    reg [3:0] clk_cnt;
    reg [6:0] cyc_cnt;
    reg       div_flag;
    reg       clk_out_r;
    wire [4:0] div = div_flag ? div_o : div_e;

    always @(posedge clk_in or negedge rst) begin
        if (!rst) clk_cnt <= 4'd0;
        else      clk_cnt <= (clk_cnt == div - 1) ? 4'd0 : clk_cnt + 4'd1;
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
        if (!rst) clk_out_r <= 1'b0;
        else      clk_out_r <= (clk_cnt <= ((div >> 2) + 1));
    end

    assign clk_out = clk_out_r;
endmodule
