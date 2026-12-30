module RefModule (
    input  clk,
    input  rst_n,
    input  a,
    output reg match
);
    // 8-bit shift register of the most recent inputs (a_tem[0] is the newest bit).
    // match is registered: it reports the comparison of the value a_tem held at the previous edge.
    reg [7:0] a_tem;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a_tem <= 8'b0;
            match <= 1'b0;
        end else begin
            a_tem <= {a_tem[6:0], a};
            match <= (a_tem == 8'b0111_0001);
        end
    end
endmodule
