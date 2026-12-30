`default_nettype wire

// Amount tracked in 0.5-yuan units.  Prices: beverage 1 = 3, beverage 2 = 5.
// Outputs are combinational in the registered amount and the current sel;
// rst is an asynchronous active-low reset that forces amount and outputs to 0.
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
    reg [3:0] amt;
    wire [3:0] price = sel ? 4'd5 : 4'd3;
    wire       vend  = (amt >= price);

    always @(posedge clk or negedge rst) begin
        if (!rst)      amt <= 4'd0;
        else if (vend) amt <= 4'd0;          // coins presented in the vend cycle are not counted
        else if (d1)   amt <= amt + 4'd1;    // d1 has priority when both are high
        else if (d2)   amt <= amt + 4'd2;
    end

    always @(*) begin
        out1 = rst && !sel && vend;
        out2 = rst &&  sel && vend;
        out3 = rst && (amt > price);
    end
endmodule
