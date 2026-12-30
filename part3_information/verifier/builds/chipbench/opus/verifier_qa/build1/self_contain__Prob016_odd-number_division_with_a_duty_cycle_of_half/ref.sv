// Reference: divide-by-7, 50% duty. Counter 0..6 on rising edges (cleared by the async active-low
// reset). clkp (posedge) and clkn (negedge) are set when the counter is 3 and cleared when it is 6;
// clk_out7 = clkp | clkn: high from the falling edge while the counter is 3 until the rising edge
// where it wraps 6 -> 0.
module RefModule (
    input  clk_in,
    input  rst,
    output clk_out7
);
    reg [2:0] cnt;
    reg       clkp, clkn;
    always @(posedge clk_in or negedge rst) begin
        if (!rst) cnt <= 3'd0;
        else      cnt <= (cnt == 3'd6) ? 3'd0 : cnt + 3'd1;
    end
    always @(posedge clk_in or negedge rst) begin
        if (!rst)              clkp <= 1'b0;
        else if (cnt == 3'd3)  clkp <= 1'b1;
        else if (cnt == 3'd6)  clkp <= 1'b0;
    end
    always @(negedge clk_in or negedge rst) begin
        if (!rst)              clkn <= 1'b0;
        else if (cnt == 3'd3)  clkn <= 1'b1;
        else if (cnt == 3'd6)  clkn <= 1'b0;
    end
    assign clk_out7 = clkp | clkn;
endmodule
