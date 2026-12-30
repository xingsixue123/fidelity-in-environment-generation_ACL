// Reference model: 8.7x fractional clock divider (output is a clock)
//   super period = M_N (87) input cycles = 3 periods of div_e (8) + 7 periods of div_o (9)
//   cyc_cnt counts 0..M_N-1; the period length flips to the odd length after cyc_cnt == c89-1 (23)
//   and back to the even length after cyc_cnt == M_N-1 (86)
//   in-period counter cnt counts 0..div-1 (div = current period length)
//   clk_out is registered: after each rising edge it is 1 iff the in-period counter (value before the edge) <= (div>>2)+1
//   -> first rising edge after reset release sets clk_out (cnt == 0), high for 4 input cycles of each period
//   rst active low, asynchronous: clk_out is 0 (and all state cleared) while rst is low
module RefModule #(
    parameter M_N   = 8'd87,
    parameter c89   = 8'd24,
    parameter div_e = 5'd8,
    parameter div_o = 5'd9
) (
    input  clk_in,
    input  rst,
    output clk_out
);
    reg [7:0] cyc_cnt;
    reg [4:0] cnt;
    reg       use_odd;
    reg       q;

    wire [4:0] div = use_odd ? div_o : div_e;
    wire [4:0] hi_end = (div >> 2) + 5'd1;

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            cyc_cnt <= 8'd0;
            cnt     <= 5'd0;
            use_odd <= 1'b0;
            q       <= 1'b0;
        end else begin
            q <= (cnt <= hi_end);
            if (cnt == div - 5'd1) cnt <= 5'd0;
            else                   cnt <= cnt + 5'd1;
            if (cyc_cnt == M_N - 8'd1) begin
                cyc_cnt <= 8'd0;
                use_odd <= 1'b0;
            end else begin
                cyc_cnt <= cyc_cnt + 8'd1;
                if (cyc_cnt == c89 - 8'd1) use_odd <= 1'b1;
            end
        end
    end

    assign clk_out = q;
endmodule
