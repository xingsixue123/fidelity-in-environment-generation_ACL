// Reference model: pulse synchronizer (toggle flag in the fast domain, two-flop synchronizer and
// change detector in the slow domain, registered output).
//   - every clk_fast edge with data_in=1 (level) toggles `flag`
//   - slow side: s1 <= flag, s2 <= s1, data_out <= s1 ^ s2  (registered)
//   => data_out is 1 from the 2nd until the 3rd clk_slow rising edge after the sampling clk_fast edge
// rst_n is an asynchronous active-low reset for all state.
module RefModule (
    input  clk_fast,
    input  clk_slow,
    input  rst_n,
    input  data_in,
    output reg data_out
);
    reg flag;
    reg s1, s2;

    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n)       flag <= 1'b0;
        else if (data_in) flag <= ~flag;
    end

    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            s1       <= 1'b0;
            s2       <= 1'b0;
            data_out <= 1'b0;
        end else begin
            s1       <= flag;
            s2       <= s1;
            data_out <= s1 ^ s2;
        end
    end
endmodule
