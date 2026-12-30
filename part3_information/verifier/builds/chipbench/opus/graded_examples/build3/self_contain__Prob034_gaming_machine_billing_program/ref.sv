`default_nettype wire

module RefModule (
    input        clk,
    input        rst_n,
    input  [9:0] money,
    input        set,
    input        boost,
    output [9:0] remain,
    output       yellow,
    output       red
);
    reg [9:0] r_remain;
    reg       r_yellow, r_red;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            r_remain <= 10'd0;
            r_yellow <= 1'b0;
            r_red    <= 1'b0;
        end else begin
            // registered warnings: based on the balance before this edge and the current mode
            r_yellow <= (r_remain > 10'd0) && (r_remain < 10'd10);
            r_red    <= boost ? (r_remain < 10'd2) : (r_remain < 10'd1);
            // charging has priority; otherwise deduct 1 (normal) / 2 (boost) if the balance allows it
            if (set)                           r_remain <= r_remain + money;
            else if (boost && r_remain >= 10'd2)  r_remain <= r_remain - 10'd2;
            else if (!boost && r_remain >= 10'd1) r_remain <= r_remain - 10'd1;
        end
    end

    // outputs undefined before the first reset
    reg seen_rst = 1'b0;
    always @(negedge rst_n) seen_rst = 1'b1;
    assign remain = seen_rst ? r_remain : 10'bx;
    assign yellow = seen_rst ? r_yellow : 1'bx;
    assign red    = seen_rst ? r_red    : 1'bx;
endmodule
