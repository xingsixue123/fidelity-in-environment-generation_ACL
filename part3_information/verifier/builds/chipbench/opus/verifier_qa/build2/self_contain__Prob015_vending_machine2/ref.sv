`default_nettype wire
module RefModule (
    input      clk,
    input      rst,     // active low, asynchronous
    input      d1,      // 0.5 yuan
    input      d2,      // 1 yuan
    input      sel,     // 0: beverage 1 (1.5), 1: beverage 2 (2.5)
    output reg out1,
    output reg out2,
    output reg out3
);
    reg  [3:0] amount;                       // in units of 0.5 yuan
    wire [3:0] price = sel ? 4'd5 : 4'd3;
    wire       disp  = (amount >= price);

    always @(*) begin
        if (!rst) begin
            out1 = 1'b0; out2 = 1'b0; out3 = 1'b0;
        end else begin
            out1 = disp & ~sel;
            out2 = disp &  sel;
            out3 = disp & (amount > price);
        end
    end

    always @(posedge clk or negedge rst) begin
        if (!rst)      amount <= 4'd0;
        else if (disp) amount <= 4'd0;       // coins presented in the dispensing cycle are not counted
        else if (d1)   amount <= amount + 4'd1;
        else if (d2)   amount <= amount + 4'd2;
    end
endmodule
