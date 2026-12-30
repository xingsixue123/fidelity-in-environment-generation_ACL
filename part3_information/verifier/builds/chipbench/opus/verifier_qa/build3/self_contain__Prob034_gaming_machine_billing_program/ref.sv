// Reference: prepaid billing. set adds money (mod 1024, no deduction that
// cycle); otherwise deduct 1 (normal) or 2 (boost) if enough balance.
// yellow / red are registered from the pre-edge remain (red threshold uses the
// boost sampled at the same edge). Async active-low reset.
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
        if (!rst_n)      remain <= 10'd0;
        else if (set)    remain <= remain + money;
        else if (boost)  remain <= (remain >= 10'd2) ? remain - 10'd2 : remain;
        else             remain <= (remain >= 10'd1) ? remain - 10'd1 : remain;
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            yellow <= 1'b0;
            red    <= 1'b0;
        end else begin
            yellow <= (remain > 10'd0) && (remain < 10'd10);
            red    <= boost ? (remain < 10'd2) : (remain < 10'd1);
        end
    end
endmodule
