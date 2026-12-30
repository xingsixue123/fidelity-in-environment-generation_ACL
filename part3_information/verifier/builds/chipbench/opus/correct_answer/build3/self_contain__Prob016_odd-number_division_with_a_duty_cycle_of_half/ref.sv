// Reference model: divide-by-7 clock with 50% duty cycle.
// cnt: mod-7 counter on posedge clk_in (0 after reset). clkp (posedge) and clkn (negedge) are set when
// cnt == 3 and cleared when cnt == 6; clk_out7 = clkp | clkn. rst active low (sync/async not specified).
module RefModule (
    input  clk_in,
    input  rst,
    output clk_out7
);
    reg [2:0] cnt;
    reg clkp, clkn;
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
