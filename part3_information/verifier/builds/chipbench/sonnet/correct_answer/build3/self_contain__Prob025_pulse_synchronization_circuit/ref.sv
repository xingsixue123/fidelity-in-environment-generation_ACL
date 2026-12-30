// Reference model: pulse synchronizer (fast domain -> slow domain), toggle-flag scheme.
// Every clk_fast edge that samples data_in == 1 toggles a flag; the slow domain samples the flag
// (sync1 at the 1st slow edge, sync2 at the 2nd) and flags a change as a one slow-cycle pulse:
// data_out is 1 from the 2nd up to the 3rd clk_slow edge after the sampling clk_fast edge.
module RefModule (
    input  clk_fast,
    input  clk_slow,
    input  rst_n,
    input  data_in,
    output reg data_out
);
    reg flag;          // fast-domain toggle flag
    reg s1, s2;        // slow-domain synchronizer stages

    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n)
            flag <= 1'b0;
        else if (data_in == 1'b1)
            flag <= ~flag;
    end

    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            s1       <= 1'b0;
            s2       <= 1'b0;
            data_out <= 1'b0;
        end else begin
            s1       <= flag;
            s2       <= s1;
            data_out <= (s1 != s2);
        end
    end
endmodule
