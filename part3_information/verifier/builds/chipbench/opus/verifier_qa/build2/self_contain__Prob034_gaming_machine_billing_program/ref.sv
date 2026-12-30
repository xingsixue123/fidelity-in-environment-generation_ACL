`default_nettype wire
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
            if (set)        remain <= remain + money;          // wraps modulo 1024; no deduction
            else if (boost) remain <= (remain < 10'd2) ? remain : remain - 10'd2;
            else            remain <= (remain < 10'd1) ? remain : remain - 10'd1;
            yellow <= (remain > 10'd0) && (remain < 10'd10);
            red    <= boost ? (remain < 10'd2) : (remain < 10'd1);
        end
    end
endmodule
