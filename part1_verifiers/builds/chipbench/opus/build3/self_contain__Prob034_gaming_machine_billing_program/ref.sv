// Reference model: game billing. At each rising edge: set -> remain += money (no deduction);
// else deduct 2 (boost) or 1 (normal) if remain is at least that amount, otherwise hold.
// yellow/red are registered from the pre-edge remain (and the boost input at that edge):
// yellow = 0 < remain < 10, red = remain < (boost ? 2 : 1).
// Async active-low reset: remain = 0, yellow = 0; the reset value of red is not specified ('x until
// the first edge after release).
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
            remain <= 10'd0; yellow <= 1'b0; red <= 1'bx;
        end else begin
            yellow <= (remain > 10'd0) && (remain < 10'd10);
            red    <= boost ? (remain < 10'd2) : (remain < 10'd1);
            if (set)                         remain <= remain + money;
            else if (boost && remain >= 2)   remain <= remain - 10'd2;
            else if (!boost && remain >= 1)  remain <= remain - 10'd1;
        end
    end
endmodule
