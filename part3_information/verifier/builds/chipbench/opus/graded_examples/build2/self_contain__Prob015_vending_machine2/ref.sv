module RefModule (
    input      clk,
    input      rst,     // active-low asynchronous reset
    input      d1,      // 0.5 yuan, level: every cycle high adds 0.5
    input      d2,      // 1 yuan, level: every cycle high adds 1 (ignored if d1 is also high)
    input      sel,     // 0: beverage 1 (1.5 yuan), 1: beverage 2 (2.5 yuan)
    output reg out1,
    output reg out2,
    output reg out3
);
    reg [3:0] amt;      // accumulated amount in units of 0.5 yuan (never exceeds 6)

    wire vend = sel ? (amt >= 4'd5) : (amt >= 4'd3);

    always @(*) begin
        if (!rst) begin
            out1 = 1'b0; out2 = 1'b0; out3 = 1'b0;
        end else if (!sel) begin
            out1 = (amt >= 4'd3); out2 = 1'b0; out3 = (amt > 4'd3);
        end else begin
            out1 = 1'b0; out2 = (amt >= 4'd5); out3 = (amt > 4'd5);
        end
    end

    always @(posedge clk or negedge rst) begin
        if (!rst)      amt <= 4'd0;
        else if (vend) amt <= 4'd0;          // coins presented in the vending cycle are not counted
        else if (d1)   amt <= amt + 4'd1;
        else if (d2)   amt <= amt + 4'd2;
    end
endmodule
