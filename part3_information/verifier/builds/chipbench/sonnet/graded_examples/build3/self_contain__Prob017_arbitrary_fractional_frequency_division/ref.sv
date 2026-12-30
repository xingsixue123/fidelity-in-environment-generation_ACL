// Reference model: 8.7x fractional frequency divider.
// Per 87 input cycles: 3 even periods (8 cycles) followed by 7 odd periods (9 cycles).
//  - in-period counter clk_cnt counts 0..div-1 (div = 8 or 9), cyc_cnt counts 0..86, odd flag flips when
//    cyc_cnt == c89-1 (23) and cyc_cnt == M_N-1 (86).
//  - clk_out is a register: clk_out <= (clk_cnt <= (div>>2)+1)  -> high for the 4 cycles following the
//    first edge of every period (first rising edge after rst goes high is when it first rises).
//  - rst is asynchronous active-low: clk_out (and all state) cleared immediately while rst is low.
module RefModule (
    input  clk_in,
    input  rst,
    output clk_out
);
    parameter M_N   = 8'd87;
    parameter c89   = 8'd24;
    parameter div_e = 5'd8;
    parameter div_o = 5'd9;

    reg [7:0] cyc_cnt;
    reg [4:0] clk_cnt;
    reg       odd;
    reg       q;

    wire [4:0] div = odd ? div_o : div_e;

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            cyc_cnt <= 8'd0;
            clk_cnt <= 5'd0;
            odd     <= 1'b0;
            q       <= 1'b0;
        end else begin
            cyc_cnt <= (cyc_cnt == M_N - 1) ? 8'd0 : cyc_cnt + 8'd1;
            clk_cnt <= (clk_cnt == div - 1) ? 5'd0 : clk_cnt + 5'd1;
            if (cyc_cnt == M_N - 1 || cyc_cnt == c89 - 1) odd <= ~odd;
            q <= (clk_cnt <= ((div >> 2) + 1));
        end
    end

    assign clk_out = q;
endmodule
