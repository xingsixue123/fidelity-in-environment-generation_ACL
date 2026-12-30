// Reference model: divide-by-7 with 50% duty: mod-7 counter on posedge; clkp (posedge) and clkn
// (negedge) set at counter==3 and cleared at counter==6; clk_out7 = clkp | clkn.
// rst active low (sync vs async not specified; not compared while rst is low).
module RefModule (
    input  clk_in,
    input  rst,
    output clk_out7
);
    reg [2:0] cnt;
    reg       clkp, clkn;
    always @(posedge clk_in or negedge rst) begin
        if (!rst)             cnt <= 3'd0;
        else if (cnt == 3'd6) cnt <= 3'd0;
        else                  cnt <= cnt + 3'd1;
    end
    always @(posedge clk_in or negedge rst) begin
        if (!rst)             clkp <= 1'b0;
        else if (cnt == 3'd3) clkp <= 1'b1;
        else if (cnt == 3'd6) clkp <= 1'b0;
    end
    always @(negedge clk_in or negedge rst) begin
        if (!rst)             clkn <= 1'b0;
        else if (cnt == 3'd3) clkn <= 1'b1;
        else if (cnt == 3'd6) clkn <= 1'b0;
    end
    assign clk_out7 = clkp | clkn;
endmodule
