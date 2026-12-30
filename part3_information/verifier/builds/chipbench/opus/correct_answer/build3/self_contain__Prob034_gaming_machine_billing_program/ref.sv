// Reference model: gaming machine billing. At each rising edge: set = 1 -> remain += money (no deduction);
// otherwise remain -= (boost ? 2 : 1) if remain is at least that amount, else remain holds.
// yellow / red are registered from the balance before the edge: yellow <= 0 < remain < 10,
// red <= remain < (boost ? 2 : 1). Asynchronous active-low reset: remain = 0, yellow = 0; the value of red
// before the first edge after reset is not specified ('x, not compared).
module RefModule (
    input             clk,
    input             rst_n,
    input      [9:0]  money,
    input             set,
    input             boost,
    output reg [9:0]  remain,
    output reg        yellow,
    output reg        red
);
    wire [9:0] ded = boost ? 10'd2 : 10'd1;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            remain <= 10'd0; yellow <= 1'b0; red <= 1'bx;
        end else begin
            yellow <= (remain > 10'd0) && (remain < 10'd10);
            red    <= (remain < ded);
            if (set)                 remain <= remain + money;
            else if (remain >= ded)  remain <= remain - ded;
        end
    end
endmodule
