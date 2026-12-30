module RefModule (
    input  wire clk_fast,
    input  wire clk_slow,
    input  wire rst_n,
    input  wire data_in,
    output reg  data_out
);
    reg flag_fast;
    reg sync1, sync2;

    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n)
            flag_fast <= 1'b0;
        else if (data_in)
            flag_fast <= ~flag_fast;
    end

    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            sync1 <= 1'b0;
            sync2 <= 1'b0;
            data_out <= 1'b0;
        end else begin
            sync1 <= flag_fast;
            sync2 <= sync1;
            data_out <= sync1 ^ sync2;
        end
    end
endmodule
