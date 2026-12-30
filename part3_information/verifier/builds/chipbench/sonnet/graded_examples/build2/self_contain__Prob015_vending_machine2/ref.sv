// Reference vending machine. amt counts 0.5 yuan units. Reset (active low, rst) is asynchronous: amount and outputs are 0 at once.
// Outputs are combinational in (amt, sel): in a cycle, out1 = !sel & amt>=3, out2 = sel & amt>=5, out3 = amt > price(sel).
// At the rising edge ending a vending cycle amt returns to 0 and coins presented in that cycle are ignored.
// d1 / d2 are level signals (d1 has priority).
module RefModule (
    input  clk,
    input  rst,
    input  d1,
    input  d2,
    input  sel,
    output reg out1,
    output reg out2,
    output reg out3
);
    reg [3:0] amt;
    wire vend = sel ? (amt >= 4'd5) : (amt >= 4'd3);

    always @(posedge clk or negedge rst) begin
        if (!rst)        amt <= 4'd0;
        else if (vend)   amt <= 4'd0;
        else if (d1)     amt <= amt + 4'd1;
        else if (d2)     amt <= amt + 4'd2;
    end

    always @(*) begin
        out1 = 1'b0; out2 = 1'b0; out3 = 1'b0;
        if (rst) begin
            if (!sel) begin out1 = (amt >= 4'd3); out3 = (amt > 4'd3); end
            else      begin out2 = (amt >= 4'd5); out3 = (amt > 4'd5); end
        end
    end
endmodule
