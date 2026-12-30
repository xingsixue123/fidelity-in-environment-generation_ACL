module RefModule (
    input        clk,
    input        rst_n,
    input  [9:0] money,
    input        set,
    input        boost,
    output reg [9:0] remain,
    output reg yellow,
    output reg red
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            remain <= 10'd0;
            yellow <= 1'b0;
            red    <= 1'b0;
        end else begin
            // charging has priority over deduction; 10-bit wrap-around on overflow
            if (set)
                remain <= remain + money;
            else if (boost) begin
                if (remain >= 10'd2) remain <= remain - 10'd2;
            end else begin
                if (remain >= 10'd1) remain <= remain - 10'd1;
            end
            // registered warnings: based on remain before this edge and boost at this edge
            yellow <= (remain > 10'd0) && (remain < 10'd10);
            red    <= boost ? (remain < 10'd2) : (remain < 10'd1);
        end
    end
endmodule
