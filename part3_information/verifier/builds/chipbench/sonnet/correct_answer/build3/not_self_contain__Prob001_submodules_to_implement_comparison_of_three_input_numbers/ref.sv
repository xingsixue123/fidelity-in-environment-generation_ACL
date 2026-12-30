// helper: smaller of two unsigned 8-bit values
module Ref_min2 (
    input  [7:0] x,
    input  [7:0] y,
    output [7:0] m
);
    assign m = (y < x) ? y : x;
endmodule

module RefModule (
    input        clk,
    input        rst_n,
    input  [7:0] a,
    input  [7:0] b,
    input  [7:0] c,
    output reg [7:0] d
);
    wire [7:0] m_ab, m_abc;
    reg  [7:0] stage1;       // min of the inputs sampled at the previous edge

    Ref_min2 u0 (.x(a),    .y(b), .m(m_ab));
    Ref_min2 u1 (.x(m_ab), .y(c), .m(m_abc));

    // two register stages, both cleared asynchronously (active low)
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            stage1 <= 8'd0;
            d      <= 8'd0;
        end else begin
            stage1 <= m_abc;
            d      <= stage1;
        end
    end
endmodule
