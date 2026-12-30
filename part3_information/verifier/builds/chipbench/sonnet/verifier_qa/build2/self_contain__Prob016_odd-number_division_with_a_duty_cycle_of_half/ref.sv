module RefModule (
    input  clk_in,
    input  rst,
    output clk_out7
);
    reg [2:0] cnt;      // mod-7 counter on posedge
    reg       clkp;     // set at cnt==3, cleared at cnt==6 (posedge clocked)
    reg       clkn;     // same on negedge
    always @(posedge clk_in or negedge rst) begin
        if (!rst) cnt <= 3'd0;
        else      cnt <= (cnt == 3'd6) ? 3'd0 : cnt + 3'd1;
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
