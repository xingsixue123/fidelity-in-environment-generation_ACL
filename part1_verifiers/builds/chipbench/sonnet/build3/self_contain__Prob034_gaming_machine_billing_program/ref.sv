// Reference: gaming machine billing.
//  set=1      : remain <= remain + money (no deduction in that cycle)
//  set=0      : remain <= remain - (boost ? 2 : 1) if remain >= that amount, else hold
//  yellow/red : registered, computed from the balance BEFORE the edge (previous cycle's remain):
//               yellow <= (0 < remain < 10);  red <= boost ? (remain < 2) : (remain < 1)
//  async active-low reset: remain = 0, yellow = 0, red = 0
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
