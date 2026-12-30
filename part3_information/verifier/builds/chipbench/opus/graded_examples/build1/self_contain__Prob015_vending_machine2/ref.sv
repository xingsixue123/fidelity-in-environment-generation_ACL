module RefModule (
    input  wire clk,
    input  wire rst,
    input  wire d1,
    input  wire d2,
    input  wire sel,
    output reg  out1,
    output reg  out2,
    output reg  out3
);
    // amount in units of 0.5 yuan (max reachable value is 6 = 3.0 yuan)
    reg  [3:0] amt;
    wire [3:0] price = sel ? 4'd5 : 4'd3;   // 2.5 yuan : 1.5 yuan
    wire       vend  = (amt >= price);

    // Mealy outputs from the accumulated amount and the current sel
    always @(*) begin
        out1 = rst && !sel && vend;
        out2 = rst &&  sel && vend;
        out3 = rst && vend && (amt > price);
    end

    // Accumulator: async active-low reset; cleared at the edge ending a
    // vending cycle (coins of that cycle are not counted); d1 has priority.
    always @(posedge clk or negedge rst) begin
        if (!rst)      amt <= 4'd0;
        else if (vend) amt <= 4'd0;
        else if (d1)   amt <= amt + 4'd1;
        else if (d2)   amt <= amt + 4'd2;
    end
endmodule
