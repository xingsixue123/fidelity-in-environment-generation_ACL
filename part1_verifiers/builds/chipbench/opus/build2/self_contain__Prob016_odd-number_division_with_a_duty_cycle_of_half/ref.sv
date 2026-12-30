`timescale 1 ps/1 ps
// Reference: divide by 7 with 50% duty cycle. mod-7 counter on posedge (0 after reset);
// clkp (posedge) and clkn (negedge) are set when cnt==3 and cleared when cnt==6;
// clk_out7 = clkp | clkn (high from the falling edge during cnt==3 to the rising edge ending
// cnt==6). rst: active low (asynchronous here; the testbench accepts any reset kind).
module RefModule (
    input  wire clk_in,
    input  wire rst,
    output wire clk_out7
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
