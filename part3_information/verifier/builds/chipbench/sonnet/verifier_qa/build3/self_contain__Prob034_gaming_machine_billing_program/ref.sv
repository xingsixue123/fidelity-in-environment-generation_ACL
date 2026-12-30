module RefModule (
    input clk,
    input rst_n,
    input [9:0] money,
    input set,
    input boost,
    output reg [9:0] remain,
    output reg yellow,
    output reg red
);
    // Prepaid gaming machine.
    //  set=1 : remain <= remain + money (10-bit wrap-around, no deduction in that cycle)
    //  set=0 : deduct 1 (boost=0) or 2 (boost=1); if remain is smaller than the amount it holds.
    //  yellow/red are registered flags computed from the remain value held just before the edge
    //  (red uses the boost value sampled at the same edge).
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            remain <= 10'd0;
            yellow <= 1'b0;
            red    <= 1'b0;
        end else begin
            if (set)
                remain <= remain + money;
            else if (boost) begin
                if (remain >= 10'd2) remain <= remain - 10'd2;
            end else begin
                if (remain >= 10'd1) remain <= remain - 10'd1;
            end
            yellow <= (remain > 10'd0) && (remain < 10'd10);
            red    <= boost ? (remain < 10'd2) : (remain < 10'd1);
        end
    end
endmodule
