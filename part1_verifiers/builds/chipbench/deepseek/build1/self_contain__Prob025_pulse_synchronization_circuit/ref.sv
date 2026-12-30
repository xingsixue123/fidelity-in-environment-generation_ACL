module RefModule(
    input  clk_fast,
    input  clk_slow,
    input  rst_n,
    input  data_in,
    output reg data_out
);
    reg flag_fast;
    reg sync0, sync1;
    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n) flag_fast <= 1'b0;
        else if (data_in) flag_fast <= ~flag_fast;
    end
    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            sync0 <= 1'b0;
            sync1 <= 1'b0;
            data_out <= 1'b0;
        end else begin
            sync0 <= flag_fast;
            sync1 <= sync0;
            data_out <= sync0 ^ sync1;
        end
    end
endmodule
