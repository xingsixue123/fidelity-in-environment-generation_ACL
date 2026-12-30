module RefModule (
    input      clk,
    input      rst,      // active low, asynchronous
    input      d1,       // 0.5 yuan coin (level, no edge detection)
    input      d2,       // 1 yuan coin   (level, no edge detection)
    input      sel,      // 0: beverage 1 (1.5 yuan), 1: beverage 2 (2.5 yuan)
    output reg out1,
    output reg out2,
    output reg out3
);
    // amount held in units of 0.5 yuan (it never exceeds 6 because any amount >= price is cleared at the next edge)
    reg [2:0] amt;

    wire reached = sel ? (amt >= 3'd5) : (amt >= 3'd3);

    always @(posedge clk or negedge rst) begin
        if (!rst)         amt <= 3'd0;
        else if (reached) amt <= 3'd0;                     // dispensing cycle ends: amount cleared, coins of this cycle ignored
        else              amt <= amt + (d1 ? 3'd1 : (d2 ? 3'd2 : 3'd0));   // if both are high only d1 counts
    end

    // outputs are combinational in (amount registered at earlier edges, current sel); all 0 while rst is low
    always @(*) begin
        out1 = 1'b0; out2 = 1'b0; out3 = 1'b0;
        if (rst) begin
            if (!sel) begin
                out1 = (amt >= 3'd3);
                out3 = (amt >  3'd3);
            end else begin
                out2 = (amt >= 3'd5);
                out3 = (amt >  3'd5);
            end
        end
    end
endmodule
