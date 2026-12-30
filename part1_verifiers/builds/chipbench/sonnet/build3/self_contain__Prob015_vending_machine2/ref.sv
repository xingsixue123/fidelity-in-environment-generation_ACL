// Vending machine. amount is counted in units of 0.5 yuan. d1/d2 are LEVEL inputs sampled at each rising edge
// (d1 -> +1, d2 -> +2, d1 has priority). Outputs are combinational functions of (amount, sel); async active-low reset.
module RefModule (
    input      clk,
    input      rst,     // active low, asynchronous: amount and all outputs are 0 at once
    input      d1,      // 0.5 yuan
    input      d2,      // 1 yuan
    input      sel,     // 0: beverage 1 (1.5 yuan), 1: beverage 2 (2.5 yuan)
    output reg out1,
    output reg out2,
    output reg out3
);
    reg [3:0] amount;

    wire give1 = rst && !sel && (amount >= 4'd3);
    wire give2 = rst &&  sel && (amount >= 4'd5);
    wire chg   = (give1 && (amount > 4'd3)) || (give2 && (amount > 4'd5));

    always @(*) begin
        out1 = give1;
        out2 = give2;
        out3 = chg;
    end

    always @(posedge clk or negedge rst) begin
        if (!rst)                amount <= 4'd0;
        else if (give1 || give2) amount <= 4'd0;          // dispensing cycle ends: coins of this cycle are ignored
        else if (d1)             amount <= amount + 4'd1;
        else if (d2)             amount <= amount + 4'd2;
    end
endmodule
