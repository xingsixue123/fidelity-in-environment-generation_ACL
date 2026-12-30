// Reference model: 7:1 clock divider with 50% duty cycle (output clock)
//   mod-7 counter cnt on posedge clk_in (0..6, reset value 0)
//   clkp : posedge-clocked, set when cnt==3, cleared when cnt==6 (cnt value before the edge)
//   clkn : the same rule, but clocked on negedge clk_in (sees the counter value after the preceding posedge)
//   clk_out7 = clkp | clkn  -> high for 3.5 input cycles, low for 3.5 input cycles
//   rst active low (modelled asynchronous; testbench is tolerant to synchronous implementations)
module RefModule (
    input  clk_in,
    input  rst,
    output clk_out7
);
    reg [2:0] cnt;
    reg       clkp;
    reg       clkn;

    always @(posedge clk_in or negedge rst) begin
        if (!rst) cnt <= 3'd0;
        else if (cnt == 3'd6) cnt <= 3'd0;
        else cnt <= cnt + 3'd1;
    end

    always @(posedge clk_in or negedge rst) begin
        if (!rst) clkp <= 1'b0;
        else if (cnt == 3'd3) clkp <= 1'b1;
        else if (cnt == 3'd6) clkp <= 1'b0;
    end

    always @(negedge clk_in or negedge rst) begin
        if (!rst) clkn <= 1'b0;
        else if (cnt == 3'd3) clkn <= 1'b1;
        else if (cnt == 3'd6) clkn <= 1'b0;
    end

    assign clk_out7 = clkp | clkn;
endmodule
