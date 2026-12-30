// Reference: gaming machine billing.
// remain (10 bit): set=1 -> remain += money (no deduction that cycle); else deduct 1 (boost=0) or 2 (boost=1) if remain >= amount,
// otherwise hold. yellow/red are registered from the PREVIOUS value of remain (value before this edge's update):
// yellow <= (0 < remain < 10); red <= boost ? (remain < 2) : (remain < 1)  (boost = value sampled at this edge).
// Async active-low reset: remain = 0, yellow = 0, red = 0.
module RefModule (
    input        clk,
    input        rst_n,
    input  [9:0] money,
    input        set,
    input        boost,
    output reg [9:0] remain,
    output reg       yellow,
    output reg       red
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            remain <= 10'd0;
            yellow <= 1'b0;
            red    <= 1'b0;
        end else begin
            yellow <= (remain > 10'd0) && (remain < 10'd10);
            red    <= boost ? (remain < 10'd2) : (remain < 10'd1);
            if (set)        remain <= remain + money;
            else if (boost) begin if (remain >= 10'd2) remain <= remain - 10'd2; end
            else            begin if (remain >= 10'd1) remain <= remain - 10'd1; end
        end
    end
endmodule
