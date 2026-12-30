module RefModule (
    input  clk_fast,
    input  clk_slow,
    input  rst_n,
    input  data_in,
    output data_out
);
    reg flag;
    reg sync1;
    reg sync2;
    reg sync3;

    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n) begin
            flag <= 1'b0;
        end else if (data_in) begin
            flag <= ~flag;
        end
    end

    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            sync1 <= 1'b0;
            sync2 <= 1'b0;
            sync3 <= 1'b0;
        end else begin
            sync1 <= flag;
            sync2 <= sync1;
            sync3 <= sync2;
        end
    end

    assign data_out = sync2 ^ sync3;

endmodule
