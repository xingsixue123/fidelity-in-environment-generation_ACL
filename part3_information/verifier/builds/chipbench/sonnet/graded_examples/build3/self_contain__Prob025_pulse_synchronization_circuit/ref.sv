// Reference model: pulse synchronizer, fast domain -> slow domain (toggle synchronizer + edge detector).
//  - fast domain: flag toggles at every rising clk_fast edge at which data_in is 1 (level sampled).
//  - slow domain: two-flop synchronizer (b0,b1) on rising clk_slow, then a delay flop s; data_out = b1 ^ s.
//    => after the clk_fast edge F that samples data_in high: 1st clk_slow edge captures the flag in b0,
//       2nd edge moves it to b1 (data_out rises), 3rd edge moves it to s (data_out falls).
//  - rst_n: asynchronous active low, clears every flop (data_out = 0 while low).
module RefModule (
    input  clk_fast,
    input  clk_slow,
    input  rst_n,
    input  data_in,
    output data_out
);
    reg flag;
    reg b0, b1, s;

    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n)       flag <= 1'b0;
        else if (data_in) flag <= ~flag;
    end

    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            b0 <= 1'b0;
            b1 <= 1'b0;
            s  <= 1'b0;
        end else begin
            b0 <= flag;
            b1 <= b0;
            s  <= b1;
        end
    end

    assign data_out = b1 ^ s;
endmodule
