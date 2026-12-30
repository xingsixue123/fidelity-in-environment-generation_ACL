// Reference model: 7:1 clock divider with 50% duty cycle (mod-7 counter, clkp on posedge, clkn on negedge, OR).
//  cnt counts 0..6 on posedge clk_in. clkp (posedge): set when cnt==3, cleared when cnt==6.
//  clkn (negedge): same conditions, sampled at the falling edge. clk_out7 = clkp | clkn.
//  Reset is active low (modelled asynchronous).
module RefModule (
    input  clk_in,
    input  rst,
    output clk_out7
);
    reg [3:0] cnt;
    reg clkp, clkn;

    always @(posedge clk_in or negedge rst) begin
        if (!rst) cnt <= 4'd0;
        else if (cnt == 4'd6) cnt <= 4'd0;
        else cnt <= cnt + 4'd1;
    end

    always @(posedge clk_in or negedge rst) begin
        if (!rst) clkp <= 1'b0;
        else if (cnt == 4'd3) clkp <= 1'b1;
        else if (cnt == 4'd6) clkp <= 1'b0;
    end

    always @(negedge clk_in or negedge rst) begin
        if (!rst) clkn <= 1'b0;
        else if (cnt == 4'd3) clkn <= 1'b1;
        else if (cnt == 4'd6) clkn <= 1'b0;
    end

    assign clk_out7 = clkp | clkn;
endmodule
