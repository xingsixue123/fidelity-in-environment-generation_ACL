// Reference: game billing. set: remain += money (no deduction that cycle); else deduct 2 (boost)
// or 1 (normal) if remain is at least that amount, otherwise hold. yellow/red registered from the
// pre-edge remain (red uses the boost input sampled at the same edge). Asynchronous active-low reset.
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
            remain <= 10'd0; yellow <= 1'b0; red <= 1'b0;
        end else begin
            yellow <= (remain > 10'd0) && (remain < 10'd10);
            red    <= boost ? (remain < 10'd2) : (remain < 10'd1);
            if (set)        remain <= remain + money;
            else if (boost) remain <= (remain < 10'd2) ? remain : remain - 10'd2;
            else            remain <= (remain < 10'd1) ? remain : remain - 10'd1;
        end
    end
endmodule
