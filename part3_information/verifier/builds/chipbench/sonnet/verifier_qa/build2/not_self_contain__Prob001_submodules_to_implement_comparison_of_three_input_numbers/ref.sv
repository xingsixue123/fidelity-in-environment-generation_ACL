// Reference: minimum of three 8-bit values, two registers deep.
// d(after edge k) = min(a,b,c sampled at edge k-1); asynchronous active-low reset clears both stages.
module Ref_min2 (input [7:0] data_a, input [7:0] data_b, output [7:0] data_min);
    assign data_min = (data_a < data_b) ? data_a : data_b;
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
    reg  [7:0] stage1;
    Ref_min2 u0 (.data_a(a),    .data_b(b), .data_min(m_ab));
    Ref_min2 u1 (.data_a(m_ab), .data_b(c), .data_min(m_abc));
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
