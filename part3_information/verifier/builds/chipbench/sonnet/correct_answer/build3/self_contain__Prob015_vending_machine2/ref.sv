// Reference model: vending machine, level-sensitive coin inputs.
//   amount (in 0.5 yuan units) accumulates at rising clock edges: d1 -> +1, else d2 -> +2 (d1 wins if both high)
//   price (units): beverage 1 = 3 (1.5 yuan), beverage 2 = 5 (2.5 yuan); sel = 0 -> beverage 1, sel = 1 -> beverage 2
//   outputs are combinational in (amount, sel): selected beverage out = (amount >= price), out3 = (amount > price)
//   at the rising edge ending a vending cycle the amount returns to 0 and the coins of that cycle are ignored
//   rst: active low, asynchronous: amount and all outputs are 0 at once while rst is low
module RefModule (
    input      clk,
    input      rst,
    input      d1,
    input      d2,
    input      sel,
    output reg out1,
    output reg out2,
    output reg out3
);
    reg [2:0] amount;                                  // never exceeds 6 half-yuan units
    wire [2:0] price  = sel ? 3'd5 : 3'd3;
    wire       enough = (amount >= price);
    wire       excess = (amount >  price);

    always @(*) begin
        out1 = 1'b0;
        out2 = 1'b0;
        out3 = 1'b0;
        if (rst) begin
            out1 = enough & ~sel;
            out2 = enough &  sel;
            out3 = excess;
        end
    end

    always @(posedge clk or negedge rst) begin
        if (!rst)        amount <= 3'd0;
        else if (enough) amount <= 3'd0;
        else if (d1)     amount <= amount + 3'd1;
        else if (d2)     amount <= amount + 3'd2;
    end
endmodule
