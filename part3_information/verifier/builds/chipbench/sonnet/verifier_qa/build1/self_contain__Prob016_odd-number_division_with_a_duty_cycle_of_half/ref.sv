module RefModule (
    input  clk_in,
    input  rst,        // active low, asynchronous
    output clk_out7
);
    // mod-7 counter on posedge; clkp (posedge) and clkn (negedge) are set when the counter is 3 and cleared when it is 6;
    // clk_out7 = clkp | clkn : high from the falling edge while cnt==3 until the rising edge where cnt wraps 6 -> 0.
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

    always @(negedge clk_in or negedge rst) begin
        if (!rst) begin
            clkn <= 1'b0;
        end else begin
            if (cnt == 3'd3)      clkn <= 1'b1;
            else if (cnt == 3'd6) clkn <= 1'b0;
        end
    end

    assign clk_out7 = clkp | clkn;
endmodule
