`default_nettype wire
module RefModule (
    input            clk,
    input            rst_n,
    input      [7:0] a,
    input      [7:0] b,
    input      [7:0] c,
    output reg [7:0] d
);
    // stage 1: minimum of the inputs sampled at an edge; stage 2: d
    wire [7:0] m_ab  = (a < b) ? a : b;
    wire [7:0] m_abc = (m_ab < c) ? m_ab : c;
    reg  [7:0] m_r;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            m_r <= 8'd0;
            d   <= 8'd0;
        end else begin
            m_r <= m_abc;
            d   <= m_r;
        end
    end
endmodule
