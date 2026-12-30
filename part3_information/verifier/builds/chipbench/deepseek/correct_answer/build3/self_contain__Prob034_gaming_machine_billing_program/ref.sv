module RefModule(
    input             clk,
    input             rst_n,
    input      [9:0]  money,
    input             set,
    input             boost,
    output reg [9:0]  remain,
    output reg        yellow,
    output reg        red
);
    wire [9:0] ded = boost ? 10'd2 : 10'd1;   // per-cycle deduction

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            remain <= 10'd0;
            yellow <= 1'b0;
            red    <= 1'b0;
        end
        else begin
            // warning lights reflect the balance before this edge
            yellow <= (remain > 10'd0) && (remain < 10'd10);
            red    <= boost ? (remain < 10'd2) : (remain < 10'd1);

            if (set)                              // charging; no deduction this cycle
                remain <= remain + money;
            else if (remain >= ded)               // deduct, otherwise hold
                remain <= remain - ded;
        end
    end
endmodule
