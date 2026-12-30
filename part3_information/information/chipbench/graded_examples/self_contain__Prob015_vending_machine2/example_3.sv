module TopModule (
    input        clk,
    input        rst,       // active-low asynchronous reset
    input        d1,        // 0.5 yuan, level signal
    input        d2,        // 1 yuan, level signal
    input        sel,
    output reg   out1,      // beverage 1 (1.5 yuan)
    output reg   out2,      // beverage 2 (2.5 yuan)
    output reg   out3       // change (one 0.5 yuan coin)
);
    // amount tracked in units of 0.5 yuan
    reg [15:0] amt;

    // prices in 0.5 yuan units: beverage 1 = 3, beverage 2 = 5
    always @(*) begin
        if (!rst) begin
            out1 = 1'b0;
            out2 = 1'b0;
            out3 = 1'b0;
        end else if (!sel) begin
            out1 = (amt >= 16'd3);
            out2 = 1'b0;
            out3 = (amt > 16'd3);
        end else begin
            out1 = 1'b0;
            out2 = (amt >= 16'd5);
            out3 = (amt > 16'd5);
        end
    end

    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            amt <= 16'd0;
        end else begin
            if ((!sel && amt >= 16'd3) || (sel && amt >= 16'd5))
                amt <= 16'd0;                       // vend: coins in this cycle are not counted
            else if (d1)
                amt <= amt + 16'd1;                 // 0.5 yuan (takes priority over d2)
            else if (d2)
                amt <= amt + 16'd2;                 // 1 yuan
        end
    end
endmodule
