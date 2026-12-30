// Reference: minimum of three unsigned bytes with two cycles of latency:
// edge k registers min(a,b) and c; edge k+1 registers d = min of those.
// Asynchronous active-low reset clears all stages (d = 0 until the 2nd edge after release).
module RefModule (
    input            clk,
    input            rst_n,
    input      [7:0] a,
    input      [7:0] b,
    input      [7:0] c,
    output reg [7:0] d
);
    reg [7:0] m_ab, c_r;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            m_ab <= 8'd0; c_r <= 8'd0; d <= 8'd0;
        end else begin
            m_ab <= (a < b) ? a : b;
            c_r  <= c;
            d    <= (m_ab < c_r) ? m_ab : c_r;
        end
    end
endmodule
