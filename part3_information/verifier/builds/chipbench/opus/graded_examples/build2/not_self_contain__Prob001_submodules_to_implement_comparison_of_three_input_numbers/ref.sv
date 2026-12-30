// Reference: minimum of three 8-bit unsigned numbers, two cycles of latency.
module RefModule (
    input            clk,
    input            rst_n,
    input      [7:0] a,
    input      [7:0] b,
    input      [7:0] c,
    output reg [7:0] d
);
    reg  [7:0] a_r, b_r, c_r;
    wire [7:0] m_ab, m_abc;

    Ref_min2 u0 (.data_a(a_r),  .data_b(b_r), .min_out(m_ab));
    Ref_min2 u1 (.data_a(m_ab), .data_b(c_r), .min_out(m_abc));

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a_r <= 8'd0; b_r <= 8'd0; c_r <= 8'd0; d <= 8'd0;
        end else begin
            a_r <= a; b_r <= b; c_r <= c;
            d   <= m_abc;
        end
    end
endmodule

module Ref_min2 (
    input  [7:0] data_a,
    input  [7:0] data_b,
    output [7:0] min_out
);
    assign min_out = (data_a < data_b) ? data_a : data_b;
endmodule

// Environment-provided submodule of the original design (registered 2-input
// minimum).  Designs that instantiate `slave_mod` without defining it rely on
// the evaluation environment supplying it.
module slave_mod (
    input            clk,
    input            rst_n,
    input      [7:0] a,
    input      [7:0] b,
    output reg [7:0] c_out
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) c_out <= 8'd0;
        else        c_out <= (a > b) ? b : a;
    end
endmodule
