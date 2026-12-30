module RefModule (
    input  clk_in,
    input  rst,        // active low, asynchronous
    output clk_out7
);
    // mod-7 counter on the rising edge; clkp (rising-edge domain) is set when cnt==3 and cleared when cnt==6;
    // clkn does the same on the falling edge. clk_out7 = clkp | clkn: it rises at the falling edge that sees cnt==3
    // (half a cycle before the rising edge where cnt goes 3->4) and falls at the rising edge where cnt wraps 6->0.
    reg [2:0] cnt;
    reg       clkp, clkn;

    always @(posedge clk_in or negedge rst) begin
        if (!rst)           cnt <= 3'd0;
        else if (cnt == 3'd6) cnt <= 3'd0;
        else                cnt <= cnt + 3'd1;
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
