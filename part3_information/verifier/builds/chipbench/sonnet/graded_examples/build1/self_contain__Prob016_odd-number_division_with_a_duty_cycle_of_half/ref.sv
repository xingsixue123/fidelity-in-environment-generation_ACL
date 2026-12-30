`timescale 1ns/1ps
`default_nettype wire
module RefModule (
    input  clk_in,
    input  rst,
    output clk_out7
);
    // mod-7 counter on posedge clk_in; clkp (posedge): set when cnt==3, cleared when cnt==6;
    // clkn: same but clocked on negedge clk_in; clk_out7 = clkp | clkn  (high 3.5 cycles, low 3.5 cycles, rising at the
    // negedge in the middle of the cycle in which cnt==3, falling at the posedge that wraps cnt to 0).  rst: active low.
    reg [2:0] cnt;
    reg       clkp, clkn;

    always @(posedge clk_in or negedge rst) begin
        if (!rst)           cnt <= 3'd0;
        else if (cnt == 3'd6) cnt <= 3'd0;
        else                cnt <= cnt + 3'd1;
    end

    always @(posedge clk_in or negedge rst) begin
        if (!rst)               clkp <= 1'b0;
        else if (cnt == 3'd3)   clkp <= 1'b1;
        else if (cnt == 3'd6)   clkp <= 1'b0;
    end

    always @(negedge clk_in or negedge rst) begin
        if (!rst)               clkn <= 1'b0;
        else if (cnt == 3'd3)   clkn <= 1'b1;
        else if (cnt == 3'd6)   clkn <= 1'b0;
    end

    assign clk_out7 = clkp | clkn;
endmodule
