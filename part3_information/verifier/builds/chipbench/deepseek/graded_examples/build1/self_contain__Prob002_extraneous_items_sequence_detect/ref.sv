module RefModule(
    input clk,
    input rst_n,
    input a,
    output match
);
    reg [8:0] a_tem;
    reg match_f, match_b;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) match_f <= 1'b0;
        else match_f <= (a_tem[8:6] == 3'b011);
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) match_b <= 1'b0;
        else match_b <= (a_tem[2:0] == 3'b110);
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) a_tem <= 9'b0;
        else a_tem <= {a_tem[7:0], a};
    end
    assign match = match_b && match_f;
endmodule
