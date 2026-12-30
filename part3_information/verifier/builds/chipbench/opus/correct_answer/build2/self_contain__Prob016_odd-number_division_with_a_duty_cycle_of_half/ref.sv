module RefModule (
    input  clk_in,
    input  rst,        // active-low reset
    output clk_out7
);
    // mod-7 counter on the rising edge
    reg [2:0] cnt;
    reg       clkp, clkn;

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            cnt  <= 3'd0;
            clkp <= 1'b0;
        end else begin
            cnt <= (cnt == 3'd6) ? 3'd0 : cnt + 3'd1;
            if (cnt == 3'd3)      clkp <= 1'b1;
            else if (cnt == 3'd6) clkp <= 1'b0;
        end
    end

    // same decode, sampled on the falling edge (uses the same posedge counter)
    always @(negedge clk_in or negedge rst) begin
        if (!rst)             clkn <= 1'b0;
        else if (cnt == 3'd3) clkn <= 1'b1;
        else if (cnt == 3'd6) clkn <= 1'b0;
    end

    // high for 3.5 input cycles starting at the falling edge where cnt==3
    assign clk_out7 = clkp | clkn;
endmodule
