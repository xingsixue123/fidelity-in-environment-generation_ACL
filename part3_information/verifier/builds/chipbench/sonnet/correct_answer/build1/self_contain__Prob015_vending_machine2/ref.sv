// Reference model: vending machine (coins 0.5 / 1 yuan, beverages 1.5 / 2.5 yuan, 0.5 yuan change).
// amount is kept in units of 0.5 yuan and is updated on rising clk edges:
//   - d1 / d2 are level inputs: every edge at which d1 is high adds 0.5 yuan; otherwise every edge at
//     which d2 is high adds 1 yuan (d1 wins when both are high). No edge detection.
//   - in a cycle in which the accumulated amount (from earlier edges) is >= the price of the beverage
//     selected by sel (sel=0: 1.5 yuan, sel=1: 2.5 yuan) the amount returns to zero at the edge that
//     ends the cycle and the coins presented in that cycle are not counted.
// Outputs are combinational in (amount, sel) within the cycle:
//   out1 = !sel && amount>=1.5, out2 = sel && amount>=2.5, out3 = purchase && amount > price.
// rst is an active-low asynchronous reset: while low, amount = 0 and out1..out3 = 0 at once.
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
    reg  [3:0] amt;                         // accumulated money, units of 0.5 yuan
    wire [3:0] price = sel ? 4'd5 : 4'd3;
    wire       enough = (amt >= price);

    always @(*) begin
        out1 = 1'b0;
        out2 = 1'b0;
        out3 = 1'b0;
        if (rst === 1'b1) begin
            out1 = enough & ~sel;
            out2 = enough &  sel;
            out3 = enough & (amt > price);
        end
    end

    always @(posedge clk or negedge rst) begin
        if (!rst)
            amt <= 4'd0;
        else if (enough)
            amt <= 4'd0;
        else if (d1)
            amt <= amt + 4'd1;
        else if (d2)
            amt <= amt + 4'd2;
    end
endmodule
