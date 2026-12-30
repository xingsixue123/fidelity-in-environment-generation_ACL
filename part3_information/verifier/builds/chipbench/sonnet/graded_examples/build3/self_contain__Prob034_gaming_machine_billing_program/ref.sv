// Reference model: gaming machine billing (prepaid balance, normal/boost deduction, registered warning lights)
module RefModule (
    input        clk,
    input        rst_n,
    input  [9:0] money,
    input        set,
    input        boost,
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
            // warning flags are registered from the balance BEFORE this edge's update
            yellow <= (remain > 10'd0) && (remain < 10'd10);
            red    <= (remain < cost);
            // charging has priority over deduction; deduction only if enough balance
            if (set)                   remain <= remain + money;
            else if (remain >= cost)   remain <= remain - cost;
        end
    end
endmodule
