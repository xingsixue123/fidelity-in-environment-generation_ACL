// 7:1 divider with 50% duty cycle: mod-7 counter on posedge; clkp (posedge) set at cnt==3, cleared at cnt==6;
// clkn identical but on negedge; clk_out7 = clkp | clkn. rst active low (async in this model; the testbench
// only compares after the reset has been seen by a posedge and a negedge, so a sync-reset design is accepted too).
module RefModule (
    input  clk_in,
    input  rst,
    output clk_out7
);
    reg [2:0] cnt;
    reg       clkp, clkn;

    always @(posedge clk_in or negedge rst) begin
        if (!rst)            cnt <= 3'd0;
        else if (cnt == 3'd6) cnt <= 3'd0;
        else                  cnt <= cnt + 3'd1;
    end

    always @(posedge clk_in or negedge rst) begin
        if (!rst)            clkp <= 1'b0;
        else if (cnt == 3'd3) clkp <= 1'b1;
        else if (cnt == 3'd6) clkp <= 1'b0;
    end

    always @(negedge clk_in or negedge rst) begin
        if (!rst)            clkn <= 1'b0;
        else if (cnt == 3'd3) clkn <= 1'b1;
        else if (cnt == 3'd6) clkn <= 1'b0;
    end

    assign clk_out7 = clkp | clkn;
endmodule
