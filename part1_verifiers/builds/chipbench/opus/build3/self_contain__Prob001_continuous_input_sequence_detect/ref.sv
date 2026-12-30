// Reference model: 8-bit shift register a_tem (a shifted into the LSB); match is registered:
// at each edge match <= (a_tem as of the previous edge == 8'b0111_0001).
// Reset (active low) clears a_tem and match. (Sync vs async is not fixed by the specification;
// the testbench does not compare while rst_n is low.)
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
