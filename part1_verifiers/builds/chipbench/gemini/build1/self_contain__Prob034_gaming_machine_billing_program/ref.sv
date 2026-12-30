module RefModule (
    input  logic       clk,
    input  logic       rst_n,
    input  logic [9:0] money,
    input  logic       set,
    input  logic       boost,
    output reg   [9:0] remain,
    output reg         yellow,
    output reg         red
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            remain <= 10'd0;
        end else if (set) begin
            remain <= remain + money;
        end else if (boost) begin
            if (remain >= 10'd2)
                remain <= remain - 10'd2;
        end else begin
            if (remain >= 10'd1)
                remain <= remain - 10'd1;
        end
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            yellow <= 1'b0;
            red    <= 1'b0;
        end else begin
            yellow <= (remain > 10'd0 && remain < 10'd10);
            if (boost)
                red <= (remain < 10'd2);
            else
                red <= (remain < 10'd1);
        end
    end
endmodule
