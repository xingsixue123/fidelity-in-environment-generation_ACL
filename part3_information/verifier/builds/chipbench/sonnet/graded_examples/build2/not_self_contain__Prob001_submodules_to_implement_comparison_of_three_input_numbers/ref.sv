// Reference: d has two cycles of latency. Stage 1 registers min(a,b,c) at each rising edge, stage 2 registers
// stage 1. Asynchronous active-low reset clears both stages (d = 0 while rst_n is low and, because the pipeline
// is empty, still 0 after the first rising edge following release; at the second edge d = min sampled at the first).
module Ref_min2 (
    input  [7:0] data_a,
    input  [7:0] data_b,
    output [7:0] min_o
);
    assign min_o = (data_a < data_b) ? data_a : data_b;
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
    Ref_min2 u_ab  (.data_a(a),    .data_b(b), .min_o(m_ab));
    Ref_min2 u_abc (.data_a(m_ab), .data_b(c), .min_o(m_abc));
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
