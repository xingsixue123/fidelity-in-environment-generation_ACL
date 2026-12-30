module RefModule(
    input clk_fast,
    input clk_slow,
    input rst_n,
    input data_in,
    output data_out
);
    reg flag;
    reg sync0, sync1, sync2;
    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n) flag <= 0;
        else if (data_in) flag <= ~flag;
    end
    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin sync0 <= 0; sync1 <= 0; sync2 <= 0; end
        else begin sync0 <= flag; sync1 <= sync0; sync2 <= sync1; end
    end
    assign data_out = sync1 ^ sync2;
endmodule
