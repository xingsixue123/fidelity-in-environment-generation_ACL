// Reference model: 8.7x fractional divider. Super-period of 87 input cycles = 3 periods of 8 followed by
// 7 periods of 9. clk_out (registered) is high while the in-period counter is <= 3 (4 input cycles) and low
// for the rest; it first rises on the first clk_in edge after rst goes high. rst (active low) clears everything.
module RefModule (
    input      clk_in,
    input      rst,
    output reg clk_out
);
    reg [6:0] cyc;     // 0..86
    reg [3:0] cnt;     // position inside the divided period
    reg       odd;     // 1 -> current period has 9 input cycles
    wire [3:0] div = odd ? 4'd9 : 4'd8;

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            cyc     <= 7'd0;
            cnt     <= 4'd0;
            odd     <= 1'b0;
            clk_out <= 1'b0;
        end else begin
            clk_out <= (cnt <= 4'd3);
            cnt     <= (cnt == div - 4'd1) ? 4'd0 : cnt + 4'd1;
            cyc     <= (cyc == 7'd86) ? 7'd0 : cyc + 7'd1;
            if (cyc == 7'd23)      odd <= 1'b1;
            else if (cyc == 7'd86) odd <= 1'b0;
        end
    end
endmodule
