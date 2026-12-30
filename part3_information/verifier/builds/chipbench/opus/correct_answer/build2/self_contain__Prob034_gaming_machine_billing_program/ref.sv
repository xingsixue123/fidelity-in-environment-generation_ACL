module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [9:0] money,
    input  wire       set,
    input  wire       boost,
    output reg  [9:0] remain,
    output reg        yellow,
    output reg        red
);
    // set: remain += money (no deduction that cycle); else deduct 1 (normal) / 2 (boost) if enough, else hold.
    // yellow/red are registered from the balance before the edge (red uses the current mode).
    wire [9:0] ded = boost ? 10'd2 : 10'd1;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            remain <= 10'd0;
            yellow <= 1'b0;
            red    <= 1'b0;
        end else begin
            yellow <= (remain > 10'd0) && (remain < 10'd10);
            red    <= (remain < ded);
            if (set)                 remain <= remain + money;
            else if (remain >= ded)  remain <= remain - ded;
        end
    end
endmodule
