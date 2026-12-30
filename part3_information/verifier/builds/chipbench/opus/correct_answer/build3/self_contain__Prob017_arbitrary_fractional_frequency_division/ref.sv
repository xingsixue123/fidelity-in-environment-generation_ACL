// Reference model: 8.7x fractional divider. cyc_cnt counts 0..86; periods of 8 input cycles while the
// odd flag is 0, of 9 cycles while it is 1; odd is set at cyc_cnt = c89-1 = 23 and cleared at M_N-1 = 86
// (3 x 8 + 7 x 9 = 87). Within a period clk_out is registered: clk_out <= (cnt <= (div>>2)+1), i.e. high for
// 4 input cycles, starting at the first rising edge after reset release. rst active low: clk_out = 0.
module RefModule (
    input      clk_in,
    input      rst,
    output reg clk_out
);
    parameter M_N   = 8'd87;
    parameter c89   = 8'd24;
    parameter div_e = 5'd8;
    parameter div_o = 5'd9;
    reg [7:0] cyc_cnt;
    reg [4:0] cnt;
    reg       odd;
    wire [4:0] div = odd ? div_o : div_e;
    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            cyc_cnt <= 8'd0; cnt <= 5'd0; odd <= 1'b0; clk_out <= 1'b0;
        end else begin
            cyc_cnt <= (cyc_cnt == M_N - 1) ? 8'd0 : cyc_cnt + 8'd1;
            if (cyc_cnt == c89 - 1)      odd <= 1'b1;
            else if (cyc_cnt == M_N - 1) odd <= 1'b0;
            cnt     <= (cnt == div - 1) ? 5'd0 : cnt + 5'd1;
            clk_out <= (cnt <= (div >> 2) + 1);
        end
    end
endmodule
