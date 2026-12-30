// Reference model: 7:1 divider, 50% duty. mod-7 counter on posedge clk_in; clkp (posedge) and clkn (negedge)
// are set when cnt==3 and cleared when cnt==6; clk_out7 = clkp | clkn (3.5 input cycles high of 7).
module RefModule (
    input  clk_in,
    input  rst,
    output clk_out7
);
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
        if (!rst) clkn <= 1'b0;
        else if (cnt == 3'd3)      clkn <= 1'b1;
        else if (cnt == 3'd6)      clkn <= 1'b0;
    end

    assign clk_out7 = clkp | clkn;
endmodule
