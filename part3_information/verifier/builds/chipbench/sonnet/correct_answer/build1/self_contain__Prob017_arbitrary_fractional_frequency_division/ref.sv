// Reference model: 8.7x fractional clock divider (87 input cycles produce 10 output periods:
// 3 periods of 8 input cycles followed by 7 periods of 9 input cycles).
module RefModule #(
    parameter M_N   = 8'd87,   // length of the whole pattern in clk_in cycles
    parameter c89   = 8'd24,   // number of leading cycles that use the even (8) period
    parameter div_e = 5'd8,    // even period
    parameter div_o = 5'd9     // odd period
) (
    input  clk_in,
    input  rst,                // active low, asynchronous
    output reg clk_out
);
    reg [7:0] cyc_cnt;         // position inside the M_N-cycle pattern
    reg [4:0] pos;             // position inside the current divided period (starts at 0)
    wire [4:0] div = (cyc_cnt >= c89) ? div_o : div_e;

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            cyc_cnt <= 8'd0;
            pos     <= 5'd0;
            clk_out <= 1'b0;
        end else begin
            // registered output: high while the in-period counter is <= (div>>2)+1
            clk_out <= (pos <= ((div >> 2) + 5'd1));
            if (pos == div - 5'd1) pos <= 5'd0;
            else                   pos <= pos + 5'd1;
            if (cyc_cnt == M_N - 8'd1) cyc_cnt <= 8'd0;
            else                       cyc_cnt <= cyc_cnt + 8'd1;
        end
    end
endmodule
