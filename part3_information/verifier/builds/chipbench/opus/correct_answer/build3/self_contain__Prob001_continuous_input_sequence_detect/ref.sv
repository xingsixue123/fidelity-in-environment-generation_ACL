// Reference model: 8-bit shift register a_tem (LSB = newest bit); match is registered:
// at each rising edge match <= (a_tem == 8'b0111_0001) using the value a_tem held before that edge.
// Asynchronous active-low reset (negedge rst_n) clears a_tem and match.
module RefModule (
    input      clk,
    input      rst_n,
    input      a,
    output reg match
);
    reg [7:0] a_tem;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a_tem <= 8'b0;
            match <= 1'b0;
        end else begin
            a_tem <= {a_tem[6:0], a};
            match <= (a_tem == 8'b0111_0001);
        end
    end
endmodule
