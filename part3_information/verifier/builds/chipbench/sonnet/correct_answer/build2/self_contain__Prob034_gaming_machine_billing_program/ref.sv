// Reference model: gaming machine billing.
// set: remain += money (no deduction that cycle). Otherwise remain -= 1 (normal) / 2 (boost) if remain is at
// least that amount, else it holds. yellow/red are registered from the balance BEFORE the edge:
// yellow = 0 < remain < 10, red = remain < 1 (normal) / remain < 2 (boost, boost sampled at the edge).
module RefModule (
    input            clk,
    input            rst_n,
    input      [9:0] money,
    input            set,
    input            boost,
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
            if (set)
                remain <= remain + money;
            else if (boost) begin
                if (remain >= 10'd2) remain <= remain - 10'd2;
            end else begin
                if (remain >= 10'd1) remain <= remain - 10'd1;
            end
        end
    end
endmodule
