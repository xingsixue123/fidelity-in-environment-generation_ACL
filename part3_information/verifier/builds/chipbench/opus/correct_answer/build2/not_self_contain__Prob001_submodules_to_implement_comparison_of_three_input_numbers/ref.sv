// Helper: smaller of two 8-bit unsigned numbers
module Ref_min2 (
    input  wire [7:0] data_a,
    input  wire [7:0] data_b,
    output wire [7:0] data_min
);
    assign data_min = (data_a < data_b) ? data_a : data_b;
endmodule

module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [7:0] a,
    input  wire [7:0] b,
    input  wire [7:0] c,
    output reg  [7:0] d
);
    // stage 1: register inputs; stage 2: d = min of registered inputs (2 cycles of latency)
    reg  [7:0] a_q, b_q, c_q;
    wire [7:0] m_ab, m_abc;

    Ref_min2 u_m0 (.data_a(a_q),  .data_b(b_q), .data_min(m_ab));
    Ref_min2 u_m1 (.data_a(m_ab), .data_b(c_q), .data_min(m_abc));

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a_q <= 8'd0; b_q <= 8'd0; c_q <= 8'd0;
            d   <= 8'd0;
        end else begin
            a_q <= a; b_q <= b; c_q <= c;
            d   <= m_abc;
        end
    end
endmodule
