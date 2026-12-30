module RefModule (
    input      clk,
    input      rst,      // active low, asynchronous
    input      d1,       // 0.5 yuan per cycle (level)
    input      d2,       // 1 yuan per cycle (level); ignored when d1 is also high
    input      sel,      // 0: beverage 1 (1.5 yuan), 1: beverage 2 (2.5 yuan)
    output reg out1,
    output reg out2,
    output reg out3
);
    // amount in units of 0.5 yuan, accumulated at earlier rising edges
    reg [2:0] amount;

    always @(*) begin
        if (!rst) begin
            out1 = 1'b0;
            out2 = 1'b0;
            out3 = 1'b0;
        end else begin
            out1 = (sel == 1'b0) && (amount >= 3'd3);
            out2 = (sel == 1'b1) && (amount >= 3'd5);
            out3 = ((sel == 1'b0) && (amount > 3'd3)) || ((sel == 1'b1) && (amount > 3'd5));
        end
    end

    always @(posedge clk or negedge rst) begin
        if (!rst)
            amount <= 3'd0;
        else if (out1 || out2)
            amount <= 3'd0;                       // purchase done: coins in this cycle are not counted
        else if (d1)
            amount <= amount + 3'd1;
        else if (d2)
            amount <= amount + 3'd2;
    end
endmodule
