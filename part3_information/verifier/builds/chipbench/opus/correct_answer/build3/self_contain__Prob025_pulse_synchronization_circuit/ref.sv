// Reference model: pulse synchronizer from clk_fast to clk_slow (toggle + 2-flop synchronizer + edge detect).
// data_out is 1 from the 2nd until the 3rd rising edge of clk_slow after the clk_fast edge that samples
// data_in = 1. Asynchronous active-low reset: data_out = 0.
module RefModule (
    input      clk_fast,
    input      clk_slow,
    input      rst_n,
    input      data_in,
    output reg data_out
);
    reg flag, s1, s2;
    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n)       flag <= 1'b0;
        else if (data_in) flag <= ~flag;
    end
    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            s1 <= 1'b0; s2 <= 1'b0; data_out <= 1'b0;
        end else begin
            s1 <= flag;
            s2 <= s1;
            data_out <= s1 ^ s2;
        end
    end
endmodule
