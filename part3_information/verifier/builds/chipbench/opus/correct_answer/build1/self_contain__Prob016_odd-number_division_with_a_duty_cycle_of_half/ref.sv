`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: divide by 7 with 50% duty cycle.
// mod-7 counter on posedge (0 after reset); clkp (posedge) set when count==3, cleared when
// count==6; clkn the same on negedge; clk_out7 = clkp | clkn.  rst active low (style not
// specified: the testbench only compares after the reset has been seen by both clock edges).
module RefModule (
    input  clk_in,
    input  rst,
    output clk_out7
);
    reg [2:0] cnt;
    reg       clkp, clkn;
    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            cnt <= 3'd0; clkp <= 1'b0;
        end else begin
            cnt <= (cnt == 3'd6) ? 3'd0 : cnt + 3'd1;
            if (cnt == 3'd3)      clkp <= 1'b1;
            else if (cnt == 3'd6) clkp <= 1'b0;
        end
    end
    always @(negedge clk_in or negedge rst) begin
        if (!rst)             clkn <= 1'b0;
        else if (cnt == 3'd3) clkn <= 1'b1;
        else if (cnt == 3'd6) clkn <= 1'b0;
    end
    assign clk_out7 = clkp | clkn;
endmodule
