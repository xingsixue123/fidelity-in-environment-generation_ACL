module RefModule (
    input  clk,
    input  rst_n,
    input  [9:0] money,
    input  set,
    input  boost,
    output reg [9:0] remain,
    output reg yellow,
    output reg red
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            remain <= 10'd0;
            yellow <= 1'b0;
            red <= 1'b0;
        end else begin
            yellow <= (remain > 0 && remain < 10);
            red <= boost ? (remain < 2) : (remain < 1);
            if (set) remain <= remain + money;
            else if (boost) begin if (remain >= 2) remain <= remain - 2; end
            else begin if (remain >= 1) remain <= remain - 1; end
        end
    end
endmodule
