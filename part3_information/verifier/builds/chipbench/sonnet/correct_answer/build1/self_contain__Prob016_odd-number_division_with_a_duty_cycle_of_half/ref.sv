// Reference model: 7:1 clock divider with exactly 50% duty cycle, as described by the spec:
//  - mod-7 counter on posedge clk_in (0..6, 0 after reset)
//  - clkp (posedge clocked): set when counter == 3, cleared when counter == 6
//  - clkn identical, clocked on negedge clk_in (it therefore leads clkp by half an input period)
//  - clk_out7 = clkp | clkn : rises half a clk_in period earlier than clkp (at the falling edge that
//    sees counter == 3) and falls with clkp (at the rising edge that sees counter == 6):
//    high for 3.5 and low for 3.5 input periods.
// rst is active low (modelled asynchronous); all state cleared, output 0.
module RefModule (
    input  clk_in,
    input  rst,
    output clk_out7
);
    reg [2:0] cnt;
    reg       clkp;
    reg       clkn;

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
        if (!rst)
            clkn <= 1'b0;
        else if (cnt == 3'd3)
            clkn <= 1'b1;
        else if (cnt == 3'd6)
            clkn <= 1'b0;
    end

    assign clk_out7 = clkp | clkn;
endmodule
