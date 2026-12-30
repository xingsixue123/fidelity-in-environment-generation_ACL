// Reference: 8-bit shift register a_tem; match is a registered output computed from the
// value a_tem held BEFORE the clock edge (1 extra cycle of latency). Reset clears both.
// (The reference uses an asynchronous reset; the testbench accepts sync or async reset.)
module RefModule (
    input  clk,
    input  rst_n,
    input  a,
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
