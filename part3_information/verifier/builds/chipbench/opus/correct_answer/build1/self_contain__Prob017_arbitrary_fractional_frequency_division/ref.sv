`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: 8.7x fractional divider: 3 periods of 8 then 7 periods of 9 input clocks
// (87 clocks = 10 output periods).  Within a period clk_out (registered) is high while the
// in-period counter <= (div>>2)+1, i.e. for the first 4 clocks; it first rises at the first
// edge after reset release.  clk_out is 0 while rst (active low) is low.
module RefModule (
    input      clk_in,
    input      rst,
    output     clk_out
);
    parameter M_N   = 8'd87;
    parameter c89   = 8'd24;
    parameter div_e = 5'd8;
    parameter div_o = 5'd9;
    reg [7:0] cyc;
    reg [4:0] ph;
    reg       odd;
    reg       q;
    wire [4:0] len = odd ? div_o : div_e;
    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            cyc <= 8'd0; ph <= 5'd0; odd <= 1'b0; q <= 1'b0;
        end else begin
            cyc <= (cyc == M_N - 1) ? 8'd0 : cyc + 8'd1;
            if (cyc == c89 - 1)      odd <= 1'b1;
            else if (cyc == M_N - 1) odd <= 1'b0;
            ph  <= (ph == len - 1) ? 5'd0 : ph + 5'd1;
            q   <= (ph <= (len >> 2) + 1);
        end
    end
    assign clk_out = rst & q;
endmodule
