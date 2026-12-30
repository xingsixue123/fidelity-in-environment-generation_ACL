// Reference model: gaming machine prepaid billing.
//  - set=1 : remain <= remain + money, NO deduction in that cycle.
//  - set=0 : remain <= remain - (boost ? 2 : 1) if remain >= that amount, else remain holds.
//  - yellow / red are registered and show the status of the balance BEFORE the current edge
//    (yellow: 0 < remain < 10; red: remain < 1 normal mode, remain < 2 boost mode, mode = boost at that edge).
//  - async active-low reset: remain = 0, yellow = 0, red = 0.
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
    wire [9:0] cost = boost ? 10'd2 : 10'd1;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            remain <= 10'd0;
            yellow <= 1'b0;
            red    <= 1'b0;
        end else begin
            yellow <= (remain != 10'd0) && (remain < 10'd10);
            red    <= (remain < cost);
            if (set)
                remain <= remain + money;
            else if (remain >= cost)
                remain <= remain - cost;
        end
    end
endmodule
