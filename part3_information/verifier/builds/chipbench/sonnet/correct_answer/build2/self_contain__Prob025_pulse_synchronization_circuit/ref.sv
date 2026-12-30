// Reference model: toggle flag in the fast domain on every clk_fast edge with data_in=1; two-flop
// synchroniser in the slow domain; data_out (registered) = XOR of the two synchroniser outputs, i.e. high
// from the 2nd to the 3rd clk_slow rising edge after the sampling clk_fast edge. Async active-low reset.
module RefModule (
    input      clk_fast,
    input      clk_slow,
    input      rst_n,
    input      data_in,
    output reg data_out
);
    reg flag;
    reg q1, q2;

    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n)       flag <= 1'b0;
        else if (data_in) flag <= ~flag;
    end

    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            q1       <= 1'b0;
            q2       <= 1'b0;
            data_out <= 1'b0;
        end else begin
            q1       <= flag;
            q2       <= q1;
            data_out <= q1 ^ q2;
        end
    end
endmodule
