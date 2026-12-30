module RefModule (
    input      clk,
    input      rst,     // active-low asynchronous reset
    input      d1,      // 0.5 yuan (level, one unit per cycle)
    input      d2,      // 1 yuan   (level, two units per cycle); d1 wins if both
    input      sel,     // 0: beverage 1 (1.5 yuan), 1: beverage 2 (2.5 yuan)
    output reg out1,
    output reg out2,
    output reg out3
);
    // amount in units of 0.5 yuan; never exceeds 6 (max 4 below price + 2)
    reg  [2:0] amt;
    wire [2:0] price = sel ? 3'd5 : 3'd3;
    wire       buy   = (amt >= price);

    // outputs: combinational from the registered amount and the current sel
    always @(*) begin
        out1 = rst & ~sel & buy;
        out2 = rst &  sel & buy;
        out3 = rst & buy & (amt > price);   // one 0.5 yuan coin, whatever the excess
    end

    always @(posedge clk or negedge rst) begin
        if (!rst)      amt <= 3'd0;
        else if (buy)  amt <= 3'd0;          // coins of the purchase cycle are not counted
        else if (d1)   amt <= amt + 3'd1;
        else if (d2)   amt <= amt + 3'd2;
    end
endmodule
